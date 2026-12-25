from __future__ import annotations

import contextlib
import hashlib
import io
import json
import logging
import os
import re
import tempfile
import threading
import time
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, NamedTuple

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

from ..storage import Storage
from .errors import IndexBuildError
from .settings import IndexSettings

logger = logging.getLogger(__name__)

BATCH_SIZE = 64
CLEANING_VERSION = 1
FORMAT_VERSION = 1

_FENCE = re.compile(r"^\s*```")
_PAIRED_FENCE = re.compile(r"```[\s\S]*?```")


class _State(NamedTuple):
    """One immutable state of the index in use; it is only ever replaced as a whole."""

    index: faiss.IndexFlatIP
    chunks: tuple[dict[str, str], ...]
    identity: dict[str, Any]
    saved: bool


def _reason(error: OSError) -> str:
    """Why a file could not be read, in the words of the design."""
    if isinstance(error, PermissionError):
        return "permission denied"

    if isinstance(error, FileNotFoundError):
        return "the file is not found"

    return f"{type(error).__name__}: {error}"


def _clean_prose(text: str) -> str:
    """Clean the markup of a prose text: images go, links keep their text, headings and blank runs shrink."""
    text = re.sub(r"!\[.*?\]\(.*?\)", "", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"#{1,6}\s+", "", text)
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def _split_fences(text: str) -> list[tuple[bool, str]]:
    """Split the text into prose parts and the content of paired fenced code blocks, in order.

    A fence line starts with three backticks after optional spaces. A block ends at the next
    fence line; an unclosed fence is not a code block — its fence line and its lines stay in
    the prose.
    """
    parts: list[tuple[bool, str]] = []
    prose: list[str] = []
    block: list[str] | None = None

    for line in text.splitlines(keepends=True):
        if block is None and _FENCE.match(line):
            if prose:
                parts.append((False, "".join(prose)))

            prose = []
            block = [line]
        elif block is not None and _FENCE.match(line):
            parts.append((True, "".join(block[1:])))
            block = None
        elif block is not None:
            block.append(line)
        else:
            prose.append(line)

    if block is not None:
        prose.extend(block)

    if prose:
        parts.append((False, "".join(prose)))

    return parts


def _clean_markdown(text: str, code_blocks: bool) -> str:
    """Clean the Markdown markup of the text of a file.

    Args:
        text: The text of a Markdown file.
        code_blocks: When True, the content of a paired fenced code block stays in the text
            as written; when False, a paired block is removed — the pipeline of today.

    Returns:
        The cleaned text: the prose parts without images, links and heading markup, and the
        content of the code blocks when they are indexed, joined by a double newline.
    """
    parts = _split_fences(text) if code_blocks else [(False, _PAIRED_FENCE.sub("", text))]

    cleaned = [content.strip() if is_code else _clean_prose(content) for is_code, content in parts]

    return "\n\n".join(part for part in cleaned if part)


def _split_text(text: str, size: int = 600, overlap: int = 60) -> list[str]:
    """Split text into chunks of approximately `size` characters with `overlap`."""
    if not text:
        return []

    chunks: list[str] = []
    start = 0

    while start < len(text):
        end = start + size
        if end >= len(text):
            chunks.append(text[start:])
            break

        break_point = text.rfind("\n", end - size // 5, end)
        if break_point == -1:
            break_point = end

        chunks.append(text[start:break_point])
        start = max(break_point - overlap, start + 1)

    return [c.strip() for c in chunks if c.strip()]


class Index:
    """Index of the knowledge base with semantic search — kept actual while the service runs.

    `storage`: access to the files of the knowledge base. `index_path`: file of the persisted
    index — None for the in-memory mode, where the index is built on creation and never saved.
    `default_top`: number of results of a search that does not set one. `settings`: parameters
    of indexing.

    The index in use is never modified: a rebuild makes a new state and the new one replaces
    the old in a single step. The identity of an index is the content of the files it was built
    from, the settings it was built with, and the version of the format and of the cleaning of
    the text. The service fails fast at the start and keeps running afterwards.
    """

    def __init__(
        self,
        storage: Storage,
        index_path: str | None = None,
        default_top: int = 10,
        settings: IndexSettings | None = None,
    ) -> None:
        """Access to the files of one knowledge base, in memory or through one file.

        Args:
            storage: Access to the files of the knowledge base.
            index_path: File of the persisted index. None — the index lives in memory and is
                never saved. An empty value is rejected.
            default_top: Number of results of a search that does not set one.
            settings: Parameters of indexing. None — the default settings.

        Raises:
            ValueError: If `index_path` is set but empty.
            IndexBuildError: If the embedding model cannot be loaded, or nothing usable exists
                and the first build fails.
        """
        self.storage = storage
        self.index_path = index_path
        self.default_top = default_top
        self.settings = settings if settings is not None else IndexSettings()

        if index_path is not None and not index_path:
            raise ValueError("index_path must be a non-empty string or None")

        self._rebuild_lock = threading.Lock()
        self._model_lock = threading.Lock()
        self._state_lock = threading.Lock()
        self._state: _State | None = None
        self._stale = False
        self._checked_at: str | None = None
        self._last_save_error: str | None = None

        self._model = self._load_model()
        self._start()

    @property
    def index(self) -> faiss.IndexFlatIP | None:
        """The vector index in use, or None while no index is published."""
        state = self._state
        return state.index if state is not None else None

    @property
    def chunks(self) -> list[dict[str, str]]:
        """Copies of the chunks of the index in use."""
        state = self._state
        return [dict(chunk) for chunk in state.chunks] if state is not None else []

    def index_directory(self) -> dict[str, int]:
        """Build the index anew from the files of the knowledge base and publish it — without saving.

        Like a refresh, it waits for a rebuild in course to end: rebuilds never run in parallel.

        Returns:
            The keys "files", "chunks" and "dimensions" — how many files were indexed, how many
            chunks the index holds and how many dimensions a vector has.

        Raises:
            Exception: Whatever the build raises; the index in use stays untouched.
        """
        started = time.monotonic()

        with self._rebuild_lock:
            candidate = self._build_published()
            stale = self._fingerprint(warn=False) != candidate.identity["sources"]

            self._publish(candidate, stale=stale)
            logger.info(
                "index built",
                extra={
                    "files": len(candidate.identity["sources"]),
                    "chunks": len(candidate.chunks),
                    "dimensions": candidate.index.d,
                    "duration_ms": self._duration_ms(started),
                    "stale": stale,
                },
            )
            return {
                "files": len(candidate.identity["sources"]),
                "chunks": len(candidate.chunks),
                "dimensions": candidate.index.d,
            }

    def search(self, query: str, top: int | None = None) -> list[dict[str, Any]]:
        """Find the chunks of the index in use that match a query.

        Args:
            query: Text of the search as the caller gives it; the index puts the query prefix
                before it.
            top: Number of results. None — the default number of results of the index.

        Returns:
            The nearest chunks whatever their score, sorted by score from the highest; each
            with the keys "text", "source" and "score". An empty result means an empty index.
        """
        state = self._state
        top_k = top if top is not None else self.default_top

        if state is None or not state.chunks or top_k <= 0:
            return []

        vector = self._embed([self.settings.query_prefix + query])
        distances, indices = state.index.search(vector, top_k)

        results: list[dict[str, Any]] = []

        for offset in range(indices.shape[1]):
            found = int(indices[0][offset])
            if found < 0:
                break

            chunk = state.chunks[found]
            results.append({"text": chunk["text"], "source": chunk["source"], "score": float(distances[0][offset])})

        logger.debug(
            "search completed",
            extra={"best_score": results[0]["score"] if results else None, "results": len(results)},
        )
        return results

    def save(self) -> None:
        """Save the index in use to its file.

        Raises:
            ValueError: In the in-memory mode.
        """
        if self.index_path is None:
            raise ValueError("Cannot save: index is in in-memory mode")

        with self._rebuild_lock:
            self._save_state(self._state)

    def load(self) -> bool:
        """Take the persisted index from its file as the index in use.

        Returns:
            True when the file was taken; False when the file is missing, incomplete, damaged
            or of another format — then the index in use does not change.

        Raises:
            ValueError: In the in-memory mode.
        """
        if self.index_path is None:
            raise ValueError("Cannot load: index is in in-memory mode")

        with self._rebuild_lock:
            taken = self._read_persisted()

            if taken is None:
                return False

            self._state = taken
            self._record_check()
            return True

    def is_stale(self) -> bool:
        """Tell whether the index in use still matches the knowledge base.

        Every call compares afresh and records its result, whoever makes it; the check never
        waits for a rebuild and uses no model.

        Returns:
            True when the content of the files or the settings differ from what the index was
            built from.
        """
        return self._record_check()

    def refresh(self) -> bool:
        """Bring the index in use up to date with the knowledge base.

        Rebuilds never run in parallel, and a request is served from the index in use during
        the whole refresh.

        Returns:
            True when the index was rebuilt, published and — in persistent mode — saved;
            False when there was nothing to do or a rebuild was discarded.

        Raises:
            Exception: The error of a build or of a save. The index in use stays untouched by
                a failed build; a save fails after the new index is published.
        """
        started = time.monotonic()

        with self._rebuild_lock:
            stale = self._record_check()
            logger.info("index check", extra={"stale": stale})

            if not stale:
                self._save_unsaved()
                return False

            candidate = self._build_published()

            if self._fingerprint(warn=False) != candidate.identity["sources"]:
                self._record_check()
                logger.warning(
                    "rebuild discarded: the knowledge base changed during the build",
                    extra={
                        "files": len(candidate.identity["sources"]),
                        "chunks": len(candidate.chunks),
                        "duration_ms": self._duration_ms(started),
                    },
                )
                return False

            self._publish(candidate, stale=False)
            logger.info(
                "index rebuilt",
                extra={
                    "files": len(candidate.identity["sources"]),
                    "chunks": len(candidate.chunks),
                    "duration_ms": self._duration_ms(started),
                },
            )

            if self.index_path is not None:
                self._save_state(candidate)

            return True

    def health(self) -> dict[str, Any]:
        """Facts of the index for a health report.

        Never waits for a rebuild. The state is degraded from a failed save until a save
        succeeds.

        Returns:
            The keys "status", "last_save_error", "chunks", "stale" and "checked_at" — whether
            the index is OK or degraded, the text of the last failed save or None, the number
            of chunks of the index in use, whether it is stale, and the time of the last check
            in UTC in the ISO 8601 form.
        """
        with self._state_lock:
            state = self._state
            return {
                "status": "degraded" if self._last_save_error else "ok",
                "last_save_error": self._last_save_error,
                "chunks": len(state.chunks) if state is not None else 0,
                "stale": self._stale,
                "checked_at": self._checked_at,
            }

    def _load_model(self) -> SentenceTransformer:
        """Load the embedding model of the settings.

        Returns:
            The loaded model.

        Raises:
            IndexBuildError: When the model cannot be loaded; the text names the model.
        """
        try:
            return SentenceTransformer(self.settings.embedder_model)
        except Exception as error:
            message = (
                f"embedding model '{self.settings.embedder_model}' cannot be loaded — "
                "check the name, the network access or the local path"
            )
            raise IndexBuildError(message) from error

    def _start(self) -> None:
        """Take a persisted index when it matches, or build, publish and save a new one."""
        started = time.monotonic()
        taken = self._read_persisted() if self.index_path is not None else None

        if taken is not None and self._load_taken(taken, started):
            return

        candidate = self._build_or_stay(taken)

        if candidate is None:
            return

        self._adopt(candidate, taken=taken, started=started)

    def _load_taken(self, taken: _State, started: float) -> bool:
        """Take a persisted state as the index in use and report whether it is actual."""
        self._state = taken

        if self._record_check():
            return False

        logger.info(
            "index loaded",
            extra={
                "files": len(taken.identity["sources"]),
                "chunks": len(taken.chunks),
                "duration_ms": self._duration_ms(started),
            },
        )
        return True

    def _build_or_stay(self, taken: _State | None) -> _State | None:
        """Build a new index; keep the taken one when the build fails and something was taken.

        Raises:
            IndexBuildError: When nothing usable was taken and the build fails.
        """
        try:
            return self._build()
        except Exception as error:
            if taken is None:
                raise IndexBuildError(f"the index cannot be built: {error}") from error

            logger.error("index rebuild failed; the stale index stays in use", exc_info=True)
            return None

    def _adopt(self, candidate: _State, taken: _State | None, started: float) -> None:
        """Decide over a built index by what the knowledge base did during the build."""
        changed = self._fingerprint(warn=False) != candidate.identity["sources"]

        if changed and taken is not None:
            self._record_check()
            logger.warning(
                "rebuild discarded: the knowledge base changed during the build",
                extra={
                    "files": len(candidate.identity["sources"]),
                    "chunks": len(candidate.chunks),
                    "duration_ms": self._duration_ms(started),
                },
            )
            return

        self._publish(candidate, stale=changed)
        logger.info(
            "index built" if taken is None else "index rebuilt",
            extra={
                "files": len(candidate.identity["sources"]),
                "chunks": len(candidate.chunks),
                "duration_ms": self._duration_ms(started),
                "stale": changed,
            },
        )

        if self.index_path is not None and not changed:
            with contextlib.suppress(Exception):
                self._save_state(candidate)

    def _build_published(self) -> _State:
        """Build a new index; the index in use stays untouched when the build fails.

        Raises:
            Exception: The error of the build, after an ERROR record.
        """
        try:
            return self._build()
        except Exception:
            logger.error("index rebuild failed; the index in use stays untouched", exc_info=True)
            raise

    def _publish(self, candidate: _State, stale: bool) -> None:
        """Replace the index in use with a new state in one step and record the check."""
        current = self._state
        if current is not None and current.chunks and not candidate.chunks:
            logger.warning("non-empty index replaced by an empty one")

        self._state = candidate
        self._record(stale)

    def _build(self) -> _State:
        """Build a new state from the files of the knowledge base.

        Returns:
            The built state: the vector index, the chunks and the identity of the build.

        Raises:
            Exception: Whatever the embedding model raises; the caller decides over it.
        """
        fingerprint: list[list[str]] = []
        chunks: list[dict[str, str]] = []

        for path in self.storage.list_files():
            try:
                data = self.storage.read_bytes(path)
            except OSError as error:
                logger.warning("file skipped", extra={"path": path, "reason": _reason(error)})
                continue

            fingerprint.append([path, hashlib.sha256(data).hexdigest()])

            try:
                text = data.decode("utf-8")
            except UnicodeDecodeError:
                logger.warning("file skipped", extra={"path": path, "reason": "the bytes are not valid UTF-8"})
                continue

            cleaned = _clean_markdown(text, self.settings.index_code_blocks)
            chunks.extend(
                {"text": piece, "source": path}
                for piece in _split_text(cleaned, self.settings.chunk_size, self.settings.chunk_overlap)
            )

        return self._state_of(fingerprint, chunks)

    def _state_of(self, fingerprint: list[list[str]], chunks: list[dict[str, str]]) -> _State:
        """Embed the chunks and shape them and the identity into a state."""
        texts = [self.settings.passage_prefix + chunk["text"] for chunk in chunks]
        vectors = self._embed(texts if chunks else ["probe"])

        index = faiss.IndexFlatIP(vectors.shape[1])
        if chunks:
            index.add(vectors)

        identity = {
            "sources": fingerprint,
            "settings": {
                "index": self.settings.model_dump(),
                "exclude_dir_suffixes": sorted(self.storage.exclude_dir_suffixes),
            },
            "versions": {"format": FORMAT_VERSION, "cleaning": CLEANING_VERSION},
        }
        return _State(index=index, chunks=tuple(chunks), identity=identity, saved=False)

    def _embed(self, texts: list[str]) -> np.ndarray:
        """Embed texts batch by batch, one batch under the model lock at a time.

        The model lock is released between the batches of a build, so a search waits at most
        one batch.

        Returns:
            The vectors, L2-normalized and cast to float32, with the shape
            (len(texts), dimensions).
        """
        parts = []

        for start in range(0, len(texts), BATCH_SIZE):
            with self._model_lock:
                parts.append(self._model.encode(texts[start : start + BATCH_SIZE], show_progress_bar=False))

        vectors = np.concatenate(parts, axis=0)

        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        norms[norms == 0] = 1.0

        return (vectors / norms).astype("float32")

    def _fingerprint(self, warn: bool) -> list[list[str]]:
        """Read every file of the knowledge base and hash its bytes.

        Args:
            warn: When True, a file that cannot be read writes its warning — the record of a
                build; when False, the file is left out in silence — the warning belongs to
                the build that follows.

        Returns:
            For every readable file: its relative path and the SHA-256 of its bytes.
        """
        fingerprint: list[list[str]] = []

        for path in self.storage.list_files():
            try:
                data = self.storage.read_bytes(path)
            except OSError as error:
                if warn:
                    logger.warning("file skipped", extra={"path": path, "reason": _reason(error)})
                continue

            fingerprint.append([path, hashlib.sha256(data).hexdigest()])

        return fingerprint

    def _current_identity(self) -> dict[str, Any]:
        """What identifies the content of the knowledge base and the settings right now."""
        return {
            "sources": self._fingerprint(warn=False),
            "settings": {
                "index": self.settings.model_dump(),
                "exclude_dir_suffixes": sorted(self.storage.exclude_dir_suffixes),
            },
            "versions": {"format": FORMAT_VERSION, "cleaning": CLEANING_VERSION},
        }

    def _record_check(self) -> bool:
        """Compare the knowledge base with the index in use and record the result.

        Returns:
            Whether the index in use is stale.
        """
        state = self._state
        stale = state is None or self._current_identity() != state.identity
        self._record(stale)
        return stale

    def _record(self, stale: bool) -> None:
        """Record the result and the time of a staleness check."""
        with self._state_lock:
            self._stale = stale
            self._checked_at = datetime.now(UTC).isoformat()

    def _duration_ms(self, started: float) -> int:
        """The time since `started`, in whole milliseconds."""
        return int((time.monotonic() - started) * 1000)

    def _save_unsaved(self) -> None:
        """Save the index in use in the persistent mode when it is not saved yet."""
        state = self._state
        if self.index_path is not None and state is not None and not state.saved:
            self._save_state(state)

    def _save_state(self, state: _State) -> None:
        """Write a state to the file of the index and record the outcome of the save.

        Raises:
            Exception: The error of the write, after an ERROR record; the index in use stays
                untouched.
        """
        try:
            self._write(state)
        except Exception as error:
            with self._state_lock:
                self._last_save_error = str(error)

            logger.error("index save failed", extra={"path": self.index_path}, exc_info=True)
            raise

        with self._state_lock:
            self._last_save_error = None

        if self._state is state:
            self._state = state._replace(saved=True)

    def _write(self, state: _State) -> None:
        """Write a state to the file of the index: one ZIP archive, moved into place atomically.

        The archive is built in memory, written to a temporary file of the same directory and
        moved into place in one step — the file on disk is always the previous complete index
        or the new one.
        """
        path = Path(self.index_path)
        path.parent.mkdir(parents=True, exist_ok=True)

        manifest = {
            "format_version": FORMAT_VERSION,
            "identity": state.identity,
            "chunks": len(state.chunks),
            "dimensions": state.index.d,
        }
        buffer = io.BytesIO()

        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("manifest.json", json.dumps(manifest))
            archive.writestr("chunks.json", json.dumps(list(state.chunks), ensure_ascii=False))
            archive.writestr("vectors.bin", faiss.serialize_index(state.index).tobytes())

        descriptor, temporary = tempfile.mkstemp(dir=path.parent, suffix=".tmp")

        try:
            with os.fdopen(descriptor, "wb") as file:
                file.write(buffer.getvalue())
            Path(temporary).replace(path)
        except BaseException:
            with contextlib.suppress(OSError):
                Path(temporary).unlink()
            raise

    def _read_persisted(self) -> _State | None:
        """Read the persisted index from its file.

        A metadata file of an earlier version found next to the index file is ignored and
        reported at INFO.

        Returns:
            The state read from the file, or None when the file is missing, incomplete,
            damaged or of another format — then nothing is kept.
        """
        meta_path = Path(f"{self.index_path}.meta")
        if meta_path.exists():
            logger.info("obsolete metadata file ignored", extra={"path": str(meta_path)})

        try:
            with zipfile.ZipFile(self.index_path) as archive:
                manifest = json.loads(archive.read("manifest.json"))
                chunks = json.loads(archive.read("chunks.json"))
                vectors = archive.read("vectors.bin")
        except (OSError, KeyError, ValueError, zipfile.BadZipFile):
            return None

        try:
            return self._state_from(manifest, chunks, vectors)
        except Exception:
            return None

    def _state_from(self, manifest: Any, chunks: Any, vectors: bytes) -> _State:
        """Validate what was read and shape it into a state; anything wrong raises.

        Raises:
            ValueError: When the format is not current, the chunks have other keys than text
                and source, the counts or the dimensions disagree, or the identity is missing.
        """
        self._validate_manifest(manifest, chunks)
        index = faiss.deserialize_index(np.frombuffer(vectors, dtype=np.uint8))
        self._validate_counts(manifest, chunks, index)

        identity = manifest.get("identity")
        if not isinstance(identity, dict) or set(identity) != {"sources", "settings", "versions"}:
            raise ValueError("the identity of the index is missing")

        return _State(index=index, chunks=tuple(chunks), identity=identity, saved=True)

    @staticmethod
    def _validate_manifest(manifest: Any, chunks: Any) -> None:
        """Check the format version and the shape of the read chunks.

        Raises:
            ValueError: When the format is not current or a chunk has other keys.
        """
        if manifest.get("format_version") != FORMAT_VERSION:
            raise ValueError("the format version is not current")

        if not isinstance(chunks, list):
            raise ValueError("the chunks are not a list")

        for chunk in chunks:
            if not (isinstance(chunk, dict) and set(chunk) == {"text", "source"}):
                raise ValueError("a chunk has other keys than text and source")

    @staticmethod
    def _validate_counts(manifest: Any, chunks: Any, index: faiss.IndexFlatIP) -> None:
        """Check that the counts and the dimensions of the parts agree.

        Raises:
            ValueError: When the numbers of chunks or the dimensions disagree.
        """
        if (
            index.ntotal != len(chunks)
            or index.ntotal != manifest.get("chunks")
            or index.d != manifest.get("dimensions")
        ):
            raise ValueError("the counts and the dimensions do not agree")
