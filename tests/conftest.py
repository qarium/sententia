"""Shared fixtures and the stand-in for the embedding model. PROTOTYPE for the design."""

from __future__ import annotations

import logging
import os
import sys
import threading
import types
import zlib
from pathlib import Path
from typing import Any, ClassVar

import numpy as np
import pytest

DIMENSIONS = 8


def _vector(text: str) -> Any:
    """A bag of words: every word adds one to the bucket decided by its name."""
    vector = np.zeros(DIMENSIONS, dtype="float32")
    for word in text.split():
        vector[zlib.crc32(word.encode("utf-8")) % DIMENSIONS] += 1.0
    return vector


class FakeSentenceTransformer:
    """Stands in for the embedding model at the boundary to the Hugging Face Hub.

    The vector of a text is the sum of one vector per word, so that two texts with more
    words in common are closer to each other. A model whose name starts with "missing/"
    cannot be loaded; with `failing` set, every `encode` raises. The class records every
    instance, the texts of every call and the largest number of calls that ran at the same
    time.
    """

    instances: ClassVar[list[FakeSentenceTransformer]] = []
    batches: ClassVar[list[list[str]]] = []
    max_concurrent: int = 0
    active: int = 0
    failing: bool = False
    lock = threading.Lock()

    def __init__(self, model_name_or_path: str) -> None:
        if model_name_or_path.startswith("missing/"):
            raise OSError(f"no model named {model_name_or_path}")
        self.model_name_or_path = model_name_or_path
        FakeSentenceTransformer.instances.append(self)

    def encode(self, sentences: Any, **kwargs: Any) -> Any:
        texts = [sentences] if isinstance(sentences, str) else list(sentences)
        with FakeSentenceTransformer.lock:
            FakeSentenceTransformer.active += 1
            FakeSentenceTransformer.max_concurrent = max(
                FakeSentenceTransformer.max_concurrent, FakeSentenceTransformer.active
            )
            FakeSentenceTransformer.batches.append(texts)
            if FakeSentenceTransformer.failing:
                raise RuntimeError("encode failed")
        try:
            return np.array([_vector(text) for text in texts], dtype="float32")
        finally:
            with FakeSentenceTransformer.lock:
                FakeSentenceTransformer.active -= 1


_st_module = types.ModuleType("sentence_transformers")
_st_module.SentenceTransformer = FakeSentenceTransformer  # type: ignore[attr-defined]
sys.modules["sentence_transformers"] = _st_module


def _loggers() -> list[logging.Logger]:
    return [logging.root] + [
        item for item in logging.root.manager.loggerDict.values() if isinstance(item, logging.Logger)
    ]


def _reset(logger: logging.Logger) -> None:
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
    logger.filters.clear()
    logger.setLevel(logging.NOTSET)
    logger.propagate = True
    logger.disabled = False


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch, tmp_path):
    """No SENTENTIA_* variable and no .env of the project tree reach a test; the stand-in starts clean."""
    for name in list(os.environ):
        if name.upper().startswith("SENTENTIA_"):
            monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)
    FakeSentenceTransformer.instances.clear()
    FakeSentenceTransformer.batches.clear()
    FakeSentenceTransformer.max_concurrent = 0
    FakeSentenceTransformer.active = 0
    FakeSentenceTransformer.failing = False


@pytest.fixture
def restore_logging():
    """Puts every logger back as it was — for a test that applies a logging configuration.

    A logger created during the test is reset to its initial state: without this the
    `sententia` logger created by the first such test would keep the handler and the
    `propagate = False` of the configuration, and no later test would capture its records.
    """
    existing = {
        logger.name: (list(logger.handlers), logger.level, logger.propagate, logger.disabled, list(logger.filters))
        for logger in _loggers()
    }
    yield
    for logger in _loggers():
        _reset(logger)
        if logger.name in existing:
            handlers, level, propagate, disabled, filters = existing[logger.name]
            for handler in handlers:
                logger.addHandler(handler)
            logger.setLevel(level)
            logger.propagate = propagate
            logger.disabled = disabled
            logger.filters = list(filters)


@pytest.fixture
def fake_embedder():
    """The stand-in class — its instances, calls and concurrency counters."""
    return FakeSentenceTransformer


@pytest.fixture
def write(tmp_path):
    """Writes a Markdown file under the directory of the test and returns its path."""

    def _write(relative: str, text: str = "# Title\n\nSome text.") -> Path:
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        return target

    return _write


@pytest.fixture
def knowledge_base(write):
    """Two files of a knowledge base: `auth.md` speaks of authorization, `docs/setup.md` of the installation."""
    write("auth.md", "# Auth\n\nAuthorization uses OAuth two.")
    write("docs/setup.md", "# Setup\n\nInstall the service with pip.")


@pytest.fixture
def index(knowledge_base, tmp_path):
    """An in-memory index over the two files of the knowledge base."""
    from sententia.index import Index  # noqa: PLC0415
    from sententia.storage import Storage  # noqa: PLC0415

    return Index(Storage(str(tmp_path)))


FIELDS = ("operation", "top", "path", "results", "error", "query", "best_score", "response")


@pytest.fixture
def request_log(caplog):
    """Reads the records of requests written by an adapter: level, message and the fields of the record."""
    caplog.set_level(logging.DEBUG)

    def _read() -> list[tuple[str, str, dict[str, Any]]]:
        return [
            (record.levelname, record.message, {key: value for key, value in record.__dict__.items() if key in FIELDS})
            for record in caplog.records
            if record.name == "sententia.observability.records"
        ]

    return _read


@pytest.fixture
def recording_provider():
    """The class of a provider for the tests of a caller: it records the prompts and answers with one text."""
    from sententia.llm.provider import Provider  # noqa: PLC0415

    class Recorder(Provider):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(*(args or ("http://llm.example.com", "model")), **kwargs)
            self.prompts: list[str] = []
            self.answer = "the answer"
            self.failure: Exception | None = None

        def request(self, prompt: str, timeout: float) -> str:
            self.prompts.append(prompt)
            if self.failure is not None:
                raise self.failure
            return self.answer

    return Recorder


@pytest.fixture
def answering_pipeline(index, recording_provider):
    """A pipeline over the index of the knowledge base and the recording provider: (pipeline, provider)."""
    from sententia.rag import RagPipeline  # noqa: PLC0415

    provider = recording_provider()
    return RagPipeline(index, provider), provider


REQUIRED = {
    "DATA_DIR": "{data_dir}",
    "LLM_PROTOCOL": "openai",
    "LLM_URL": "https://api.example.com",
    "LLM_MODEL": "gpt-4",
}


@pytest.fixture
def service_env(tmp_path, monkeypatch):
    """The standalone service configured through the environment; returns a setter for more variables."""

    def set(**variables: str) -> None:
        for name, value in {**REQUIRED, **variables}.items():
            monkeypatch.setenv("SENTENTIA_" + name.upper(), value.format(data_dir=tmp_path))

    return set
