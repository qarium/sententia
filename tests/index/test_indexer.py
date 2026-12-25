from __future__ import annotations

import hashlib
import json
import logging
import threading
import time
import zipfile
from pathlib import Path

import pytest
from sententia.index import Index, IndexBuildError, IndexSettings
from sententia.storage import Storage

AUTH = "# Auth\n\nAuthorization uses OAuth two."
AUTH_TEXT = "Auth\n\nAuthorization uses OAuth two."
CHANGED = "# Auth\n\nTotally different words now."
CHANGED_TEXT = "Auth\n\nTotally different words now."


def events(caplog) -> list[tuple[str, str]]:
    return [(record.levelname, record.message) for record in caplog.records if record.name == "sententia.index.indexer"]


def texts(index: Index) -> str:
    return " ".join(chunk["text"] for chunk in index.chunks)


def texts_of(results: list[dict]) -> str:
    return " ".join(item["text"] for item in results)


def run(target) -> threading.Thread:
    thread = threading.Thread(target=target)
    thread.start()
    return thread


def damage(path: Path, kind: str) -> None:
    if kind == "garbage":
        path.write_bytes(b"not an archive")
        return
    with zipfile.ZipFile(path) as archive:
        entries = {name: archive.read(name) for name in archive.namelist()}
    if kind == "truncated":
        data = path.read_bytes()
        path.write_bytes(data[: len(data) // 2])
    elif kind == "old-format":
        manifest = json.loads(entries["manifest.json"])
        manifest["format_version"] = 99
        entries["manifest.json"] = json.dumps(manifest).encode("utf-8")
    elif kind == "no-vectors":
        del entries["vectors.bin"]
    if kind != "truncated":
        with zipfile.ZipFile(path, "w") as archive:
            for name, data in entries.items():
                archive.writestr(name, data)


@pytest.fixture
def failing_save(monkeypatch):
    """Makes the move of the temporary file into place fail — the way a full disk would."""

    def start(message: str = "disk full") -> None:
        def refuse(source, destination) -> None:
            raise OSError(message)

        monkeypatch.setattr("sententia.index.indexer.os.replace", refuse)

    return start


class TestIndexContract:
    """Tests of the module under test."""

    def test_index_importable_from_facade(self) -> None:
        import sententia.index as facade  # noqa: PLC0415

        assert set(facade.__all__) == {"Index", "IndexBuildError", "IndexSettings"}

    def test_index_has_its_operations(self) -> None:
        for name in ("index_directory", "search", "save", "load", "is_stale", "refresh", "health"):
            assert callable(getattr(Index, name))


class TestIndex:
    """Tests of the module under test."""

    def test_index_in_memory_builds_from_the_files(self, index) -> None:
        assert [chunk["source"] for chunk in index.chunks] == ["auth.md", "docs/setup.md"]
        assert index.index_path is None
        assert index.index.ntotal == 2
        assert index.health()["status"] == "ok"
        assert index.is_stale() is False

    def test_index_writes_index_built_at_creation(self, index, caplog) -> None:
        caplog.set_level(logging.INFO)

        Index(index.storage)

        (record,) = [record for record in caplog.records if record.message == "index built"]
        assert (record.files, record.chunks) == (2, 2)
        assert isinstance(record.duration_ms, int)

    def test_is_stale_changes_with_the_files(self, index, write) -> None:
        before = index.health()["checked_at"]

        assert index.is_stale() is False
        write("extra.md", "# Extra\n\nMore words.")
        assert index.is_stale() is True
        (write("extra.md").parent / "extra.md").unlink()
        assert index.is_stale() is False
        assert index.health()["checked_at"] >= before

    def test_is_stale_when_a_file_changes(self, index, write) -> None:
        write("auth.md", CHANGED)

        assert index.is_stale() is True

    def test_is_stale_reports_the_time_of_the_check(self, index) -> None:
        first = index.health()["checked_at"]

        time.sleep(0.001)
        index.is_stale()

        assert index.health()["checked_at"] > first
        assert index.health()["checked_at"].endswith("+00:00")

    def test_unreadable_files_are_skipped_with_a_warning(self, knowledge_base, write, tmp_path, caplog) -> None:
        caplog.set_level(logging.WARNING)
        (tmp_path / "broken.md").write_bytes(b"\xff\xfe not text")
        locked = write("locked.md", "# Locked")
        locked.chmod(0o000)
        try:
            index = Index(Storage(str(tmp_path)))
            stale_while_locked = index.is_stale()
        finally:
            locked.chmod(0o644)

        assert stale_while_locked is False
        assert [chunk["source"] for chunk in index.chunks] == ["auth.md", "docs/setup.md"]
        assert sorted((record.path, record.reason) for record in caplog.records) == [
            ("broken.md", "the bytes are not valid UTF-8"),
            ("locked.md", "permission denied"),
        ]

    def test_is_stale_ignores_a_file_that_cannot_be_read(self, knowledge_base, write, tmp_path) -> None:
        locked = write("locked.md", "# Locked\n\nHidden words.")
        locked.chmod(0o000)
        try:
            index = Index(Storage(str(tmp_path)))

            assert index.is_stale() is False
            locked.chmod(0o644)
            assert index.is_stale() is True
        finally:
            locked.chmod(0o644)

    def test_empty_directory_gives_an_empty_index(self, tmp_path, fake_embedder) -> None:
        index = Index(Storage(str(tmp_path)))

        assert index.chunks == []
        assert fake_embedder.batches == [["probe"]]
        assert index.search("anything") == []
        assert index.health()["chunks"] == 0

    def test_file_with_broken_encoding_stays_in_the_fingerprint(self, knowledge_base, write, tmp_path) -> None:
        (tmp_path / "broken.md").write_bytes(b"\xff\xfe not text")
        index = Index(Storage(str(tmp_path)))

        assert index.is_stale() is False
        (tmp_path / "broken.md").write_bytes(b"\xfe\xff other bytes")

        assert index.is_stale() is True

    def test_index_warns_when_a_non_empty_index_becomes_empty(self, knowledge_base, tmp_path, caplog) -> None:
        index = Index(Storage(str(tmp_path)))
        caplog.set_level(logging.WARNING)
        caplog.clear()
        (tmp_path / "auth.md").unlink()
        (tmp_path / "docs" / "setup.md").unlink()

        index.refresh()

        (record,) = caplog.records
        assert record.message == "non-empty index replaced by an empty one"
        assert index.chunks == []

    def test_index_loads_the_configured_model(self, knowledge_base, tmp_path, fake_embedder) -> None:
        Index(Storage(str(tmp_path)), settings=IndexSettings(embedder_model="intfloat/multilingual-e5-small"))

        assert fake_embedder.instances[-1].model_name_or_path == "intfloat/multilingual-e5-small"

    def test_search_returns_nearest_chunks_sorted_by_score(self, index) -> None:
        results = index.search("authorization")

        assert [item["source"] for item in results] == ["auth.md", "docs/setup.md"]
        assert results[0]["score"] > results[1]["score"] > 0
        assert set(results[0]) == {"text", "source", "score"}

    def test_search_uses_default_top_and_the_top_of_the_call(self, knowledge_base, tmp_path) -> None:
        index = Index(Storage(str(tmp_path)), default_top=1)

        assert len(index.search("authorization")) == 1
        assert len(index.search("authorization", 2)) == 2

    def test_search_puts_the_prefixes_before_the_texts(self, index, fake_embedder) -> None:
        fake_embedder.batches.clear()

        index.search("authorization")

        assert fake_embedder.batches == [["query: authorization"]]

    def test_search_uses_the_prefixes_of_the_settings(self, knowledge_base, tmp_path, fake_embedder) -> None:
        index = Index(Storage(str(tmp_path)), settings=IndexSettings(passage_prefix="p/", query_prefix="q/"))
        fake_embedder.batches.clear()

        index.search("authorization")

        assert fake_embedder.batches == [["q/authorization"]]

    def test_search_finds_code_blocks_by_default(self, write, tmp_path) -> None:
        write("code.md", "Intro text.\n```python\nprint('x')  # comment\n[link](http://x)\n```\n\nOutro text.\n")

        index = Index(Storage(str(tmp_path)))

        assert "print('x')  # comment" in texts(index)
        assert "[link](http://x)" in texts(index)
        assert "```" not in texts(index)
        assert "Intro text." in texts(index)

    def test_search_drops_code_blocks_when_disabled(self, write, tmp_path) -> None:
        write("code.md", "Intro text.\n```python\nprint('x')  # comment\n```\n\nOutro text.\n")

        index = Index(Storage(str(tmp_path)), settings=IndexSettings(index_code_blocks=False))

        assert "print" not in texts(index)
        assert "Intro text." in texts(index)
        assert "Outro text." in texts(index)

    def test_search_index_uses_chunk_size_and_overlap(self, knowledge_base, tmp_path) -> None:
        small = Index(Storage(str(tmp_path)), settings=IndexSettings(chunk_size=20, chunk_overlap=5))

        assert len(small.chunks) == 5
        assert all(len(chunk["text"]) <= 20 for chunk in small.chunks)

    def test_search_on_an_empty_index_returns_nothing(self, tmp_path) -> None:
        index = Index(Storage(str(tmp_path)))

        assert index.search("anything") == []
        assert index.search("anything", 50) == []

    def test_search_with_top_zero_or_negative(self, index) -> None:
        assert index.search("authorization", 0) == []
        assert index.search("authorization", -3) == []

    def test_search_with_top_above_the_number_of_chunks(self, index) -> None:
        assert len(index.search("authorization", 50)) == 2

    def test_index_persistent_builds_and_saves_one_zip_file(self, knowledge_base, tmp_path) -> None:
        path = tmp_path / "data" / "index.bin"

        index = Index(Storage(str(tmp_path)), str(path))

        assert index.index_path == str(path)
        assert path.exists()
        assert not Path(f"{path}.meta").exists()
        assert [item.name for item in path.parent.iterdir()] == ["index.bin"]
        with zipfile.ZipFile(path) as archive:
            assert archive.namelist() == ["manifest.json", "chunks.json", "vectors.bin"]
            manifest = json.loads(archive.read("manifest.json"))
            chunks = json.loads(archive.read("chunks.json"))
        assert manifest["format_version"] == 1
        assert (manifest["chunks"], manifest["dimensions"]) == (2, 8)
        digest = lambda name: hashlib.sha256((tmp_path / name).read_bytes()).hexdigest()  # noqa: E731
        assert manifest["identity"]["sources"] == [
            ["auth.md", digest("auth.md")],
            ["docs/setup.md", digest("docs/setup.md")],
        ]
        assert manifest["identity"]["settings"]["index"]["chunk_size"] == 600
        assert manifest["identity"]["versions"] == {"format": 1, "cleaning": 1}
        assert [chunk["source"] for chunk in chunks] == ["auth.md", "docs/setup.md"]

    def test_index_loads_persisted_index_when_nothing_changed(
        self, knowledge_base, tmp_path, caplog, fake_embedder
    ) -> None:
        path = str(tmp_path / "index.bin")
        Index(Storage(str(tmp_path)), path)
        caplog.set_level(logging.INFO)
        caplog.clear()

        index = Index(Storage(str(tmp_path)), path)

        assert events(caplog) == [("INFO", "index loaded")]
        assert index.is_stale() is False
        assert len(fake_embedder.batches) == 1  # only the build of the first index embedded something

    def test_index_rebuilds_when_files_changed(self, knowledge_base, tmp_path, caplog) -> None:
        path = str(tmp_path / "index.bin")
        Index(Storage(str(tmp_path)), path)
        (tmp_path / "auth.md").write_text(CHANGED, encoding="utf-8")
        caplog.set_level(logging.INFO)
        caplog.clear()

        index = Index(Storage(str(tmp_path)), path)

        assert ("INFO", "index rebuilt") in events(caplog)
        assert CHANGED_TEXT in texts(index)
        with zipfile.ZipFile(path) as archive:
            assert "Totally" in archive.read("chunks.json").decode("utf-8")

    def test_index_rebuilds_when_a_setting_changed(self, knowledge_base, tmp_path, caplog) -> None:
        path = str(tmp_path / "index.bin")
        Index(Storage(str(tmp_path)), path)
        caplog.set_level(logging.INFO)
        caplog.clear()

        index = Index(Storage(str(tmp_path)), path, settings=IndexSettings(chunk_size=20, chunk_overlap=5))

        assert ("INFO", "index rebuilt") in events(caplog)
        assert len(index.chunks) > 2

    def test_load_replaces_the_index_in_use(self, knowledge_base, tmp_path) -> None:
        path = str(tmp_path / "index.bin")
        index = Index(Storage(str(tmp_path)), path)
        (tmp_path / "auth.md").write_text(CHANGED, encoding="utf-8")
        index.index_directory()
        assert CHANGED_TEXT in texts(index)

        assert index.load() is True

        assert AUTH_TEXT in texts(index)
        assert index.health()["stale"] is True

    def test_save_writes_the_index_in_use(self, knowledge_base, tmp_path) -> None:
        path = tmp_path / "index.bin"
        index = Index(Storage(str(tmp_path)), str(path))
        (tmp_path / "auth.md").write_text(CHANGED, encoding="utf-8")
        index.index_directory()
        saved = path.read_bytes()

        index.save()

        assert path.read_bytes() != saved
        assert Index(Storage(str(tmp_path)), str(path)).health()["stale"] is False

    def test_index_rejects_empty_index_path(self, tmp_path) -> None:
        with pytest.raises(ValueError, match="non-empty string or None"):
            Index(Storage(str(tmp_path)), "")

    @pytest.mark.parametrize("kind", ["garbage", "truncated", "old-format", "no-vectors"])
    def test_index_rebuilds_when_persisted_file_is_unusable(self, knowledge_base, tmp_path, caplog, kind) -> None:
        path = tmp_path / "index.bin"
        Index(Storage(str(tmp_path)), str(path))
        damage(path, kind)
        caplog.set_level(logging.INFO)
        caplog.clear()

        index = Index(Storage(str(tmp_path)), str(path))

        assert ("INFO", "index built") in events(caplog)
        assert len(index.chunks) == 2
        assert Index(Storage(str(tmp_path)), str(path)).is_stale() is False  # the file was replaced by a complete one

    def test_index_fails_when_model_cannot_be_loaded(self, knowledge_base, tmp_path) -> None:
        with pytest.raises(IndexBuildError) as info:
            Index(Storage(str(tmp_path)), settings=IndexSettings(embedder_model="missing/nope"))

        assert info.value.message == (
            "embedding model 'missing/nope' cannot be loaded — check the name, the network access or the local path"
        )
        assert isinstance(info.value.__cause__, OSError)

    def test_index_fails_when_first_build_fails(self, knowledge_base, tmp_path, fake_embedder) -> None:
        path = tmp_path / "index.bin"
        fake_embedder.failing = True

        with pytest.raises(IndexBuildError) as info:
            Index(Storage(str(tmp_path)), str(path))

        assert info.value.message == "the index cannot be built: encode failed"
        assert not path.exists()
        assert list(tmp_path.rglob("*.tmp")) == []

    def test_index_starts_on_stale_index_when_rebuild_fails(
        self, knowledge_base, tmp_path, fake_embedder, caplog
    ) -> None:
        path = str(tmp_path / "index.bin")
        Index(Storage(str(tmp_path)), path)
        (tmp_path / "auth.md").write_text(CHANGED, encoding="utf-8")
        caplog.set_level(logging.INFO)
        caplog.clear()
        fake_embedder.failing = True

        index = Index(Storage(str(tmp_path)), path)
        fake_embedder.failing = False

        (error,) = [record for record in caplog.records if record.levelname == "ERROR"]
        assert error.message == "index rebuild failed; the stale index stays in use"
        assert index.health()["stale"] is True
        assert AUTH_TEXT in texts(index)
        assert [item["source"] for item in index.search("authorization")] == ["auth.md", "docs/setup.md"]

    def test_index_starts_degraded_when_save_fails(self, knowledge_base, tmp_path, failing_save, fake_embedder) -> None:
        path = tmp_path / "index.bin"
        failing_save()

        index = Index(Storage(str(tmp_path)), str(path))

        assert index.health() == {
            "status": "degraded",
            "last_save_error": "disk full",
            "chunks": 2,
            "stale": False,
            "checked_at": index.health()["checked_at"],
        }
        assert not path.exists()
        assert len(fake_embedder.batches) == 1
        assert index.search("authorization")[0]["source"] == "auth.md"

    def test_save_and_load_raise_in_memory_mode(self, index) -> None:
        with pytest.raises(ValueError, match="in-memory"):
            index.save()
        with pytest.raises(ValueError, match="in-memory"):
            index.load()

    def test_load_returns_false_for_an_unusable_file(self, knowledge_base, tmp_path) -> None:
        path = tmp_path / "index.bin"
        index = Index(Storage(str(tmp_path)), str(path))
        path.write_bytes(b"garbage")

        assert index.load() is False

        assert len(index.chunks) == 2

    def test_health_reports_degraded_until_a_save_succeeds(
        self, knowledge_base, tmp_path, failing_save, monkeypatch
    ) -> None:
        path = tmp_path / "index.bin"
        failing_save()
        index = Index(Storage(str(tmp_path)), str(path))
        (tmp_path / "auth.md").write_text(CHANGED, encoding="utf-8")

        with pytest.raises(OSError, match="disk full"):
            index.refresh()

        assert index.health()["status"] == "degraded"
        monkeypatch.undo()
        index.refresh()

        assert index.health() == {
            "status": "ok",
            "last_save_error": None,
            "chunks": 2,
            "stale": False,
            "checked_at": index.health()["checked_at"],
        }

    def test_index_reports_obsolete_metadata_file(self, knowledge_base, tmp_path, caplog) -> None:
        path = tmp_path / "index.bin"
        Path(f"{path}.meta").write_text("[]", encoding="utf-8")
        caplog.set_level(logging.INFO)

        Index(Storage(str(tmp_path)), str(path))

        (record,) = [record for record in caplog.records if record.message == "obsolete metadata file ignored"]
        assert record.path == str(path) + ".meta"
        assert Path(f"{path}.meta").exists()

    def test_first_build_with_changing_base_publishes_a_stale_index(
        self, knowledge_base, tmp_path, gated, caplog
    ) -> None:
        caplog.set_level(logging.INFO)
        storage, gate = gated()
        path = tmp_path / "index.bin"
        gate.arm(2)  # the build reads 1-2: it is blocked on its second file
        holders: list[Index] = []
        thread = run(lambda: holders.append(Index(storage, str(path))))
        try:
            assert gate.reached.wait(5)
            (tmp_path / "auth.md").write_text(CHANGED, encoding="utf-8")
        finally:
            gate.release.set()
            thread.join(5)

        assert not path.exists()
        assert holders[0].health()["stale"] is True
        assert AUTH_TEXT in texts(holders[0])
        (record,) = [record for record in caplog.records if record.message == "index built"]
        assert (record.files, record.stale) == (2, True)

    def test_refresh_rebuilds_a_stale_index(self, index, write, caplog) -> None:
        caplog.set_level(logging.INFO)
        write("auth.md", CHANGED)

        assert index.refresh() is True

        assert CHANGED_TEXT in texts(index)
        assert index.is_stale() is False
        assert events(caplog) == [("INFO", "index check"), ("INFO", "index rebuilt")]

    def test_index_directory_rebuilds_and_publishes_without_saving(self, knowledge_base, tmp_path) -> None:
        path = tmp_path / "index.bin"
        index = Index(Storage(str(tmp_path)), str(path))
        saved = path.read_bytes()
        (tmp_path / "extra.md").write_text("# Extra\n\nMore words.", encoding="utf-8")

        info = index.index_directory()

        assert info == {"files": 3, "chunks": 3, "dimensions": 8}
        assert "More words" in texts(index)
        assert path.read_bytes() == saved
        assert index.refresh() is False  # nothing to rebuild; the unsaved index is saved now
        assert path.read_bytes() != saved

    def test_refresh_raises_when_build_fails(self, index, write, fake_embedder, caplog) -> None:
        caplog.set_level(logging.ERROR)
        write("auth.md", CHANGED)
        fake_embedder.failing = True

        with pytest.raises(RuntimeError, match="encode failed"):
            index.refresh()

        (record,) = caplog.records
        assert record.message == "index rebuild failed; the index in use stays untouched"
        assert AUTH_TEXT in texts(index)

    def test_refresh_raises_after_publication_when_save_fails(
        self, knowledge_base, tmp_path, failing_save, monkeypatch
    ) -> None:
        path = tmp_path / "index.bin"
        index = Index(Storage(str(tmp_path)), str(path))
        saved = path.read_bytes()
        (tmp_path / "auth.md").write_text(CHANGED, encoding="utf-8")
        failing_save()

        with pytest.raises(OSError, match="disk full"):
            index.refresh()

        assert index.health()["status"] == "degraded"
        assert index.health()["last_save_error"] == "disk full"
        assert CHANGED_TEXT in texts(index)
        assert index.health()["stale"] is False
        assert path.read_bytes() == saved
        monkeypatch.undo()

        assert index.refresh() is False

        assert index.health()["status"] == "ok"
        assert path.read_bytes() != saved

    def test_refresh_without_changes_returns_false(self, index, caplog, fake_embedder) -> None:
        caplog.set_level(logging.INFO)
        built = len(fake_embedder.batches)

        assert index.refresh() is False

        assert events(caplog) == [("INFO", "index check")]
        assert len(fake_embedder.batches) == built

    def test_refresh_discards_a_rebuild_when_files_change_meanwhile(
        self, knowledge_base, write, tmp_path, gated, caplog
    ) -> None:
        caplog.set_level(logging.INFO)
        storage, gate = gated()
        index = Index(storage)
        write("auth.md", CHANGED)
        caplog.clear()
        gate.arm(4)  # the check reads 1-2, the build reads 3-4: the build is blocked on its second file
        outcomes: list[bool] = []
        thread = run(lambda: outcomes.append(index.refresh()))
        try:
            assert gate.reached.wait(5)
            write("auth.md", "# Auth\n\nChanged again while building.")
        finally:
            gate.release.set()
            thread.join(5)

        assert outcomes == [False]
        assert events(caplog) == [
            ("INFO", "index check"),
            ("WARNING", "rebuild discarded: the knowledge base changed during the build"),
        ]
        assert AUTH_TEXT in texts(index)
        assert index.health()["stale"] is True
        caplog.clear()

        assert index.refresh() is True

        assert "Changed again" in texts(index)
        assert events(caplog) == [("INFO", "index check"), ("INFO", "index rebuilt")]

    def test_refresh_after_failed_save_repeats_only_the_save(
        self, knowledge_base, tmp_path, failing_save, monkeypatch, fake_embedder
    ) -> None:
        path = tmp_path / "index.bin"
        failing_save()
        index = Index(Storage(str(tmp_path)), str(path))
        built = len(fake_embedder.batches)
        monkeypatch.undo()

        assert index.refresh() is False

        assert len(fake_embedder.batches) == built
        assert path.exists()
        assert index.health()["status"] == "ok"

    def test_refresh_calls_are_serialized(self, knowledge_base, write, tmp_path, gated) -> None:
        storage, gate = gated()
        index = Index(storage)
        write("auth.md", CHANGED)
        gate.arm(3)  # the first refresh is blocked on the first read of its build
        outcomes: list[tuple[str, bool]] = []
        threads = [
            threading.Thread(target=lambda label=label: outcomes.append((label, index.refresh())))
            for label in ("first", "second")
        ]
        threads[0].start()
        try:
            assert gate.reached.wait(5)
            threads[1].start()
            time.sleep(0.2)
            assert gate.reads == 3  # the second refresh has not read a file: it waits for the first
        finally:
            gate.release.set()
            for thread in threads:
                thread.join(5)

        assert sorted(outcomes) == [("first", True), ("second", False)]
        assert gate.max_active == 1

    def test_index_directory_reports_stale_when_files_change(self, knowledge_base, tmp_path) -> None:
        index = Index(Storage(str(tmp_path)))
        (tmp_path / "auth.md").write_text(CHANGED, encoding="utf-8")

        index.index_directory()

        assert index.health()["stale"] is False
        assert CHANGED_TEXT in texts(index)

    def test_search_during_rebuilds_never_fails(self, index, write, fake_embedder) -> None:
        stop = threading.Event()
        failures: list[Exception] = []

        def search() -> None:
            try:
                while not stop.is_set():
                    assert index.search("authorization")[0]["source"] == "auth.md"
            except Exception as error:
                failures.append(error)

        threads = [threading.Thread(target=search) for _ in range(4)]
        for thread in threads:
            thread.start()
        try:
            for number in range(20):
                write(f"extra{number % 2}.md", f"# Extra\n\nContent number {number}.")
                index.refresh()
        finally:
            stop.set()
            for thread in threads:
                thread.join(5)

        assert failures == []
        assert fake_embedder.max_concurrent == 1

    def test_search_during_rebuild_is_served_from_the_index_in_use(
        self, knowledge_base, write, tmp_path, gated
    ) -> None:
        storage, gate = gated()
        index = Index(storage)
        write("auth.md", CHANGED)
        gate.arm(3)
        thread = run(index.refresh)
        try:
            assert gate.reached.wait(5)
            results = index.search("authorization")
            health = index.health()
        finally:
            gate.release.set()
            thread.join(5)

        assert [item["source"] for item in results] == ["auth.md", "docs/setup.md"]
        assert AUTH_TEXT in texts_of(results)
        assert (health["stale"], health["chunks"]) == (True, 2)
        assert CHANGED_TEXT in texts(index)

    def test_health_answers_while_a_rebuild_is_blocked(self, knowledge_base, write, tmp_path, gated) -> None:
        storage, gate = gated()
        index = Index(storage)
        write("auth.md", CHANGED)
        gate.arm(3)
        thread = run(index.refresh)
        try:
            assert gate.reached.wait(5)
            started = time.monotonic()
            health = index.health()
            assert time.monotonic() - started < 1
        finally:
            gate.release.set()
            thread.join(5)

        assert (health["status"], health["chunks"], health["stale"]) == ("ok", 2, True)
