# Indexing & Search

How to create an index and keep it actual. For the code that assembles the service and for a host
that embeds Sententia as a library.

`Index` holds one index of the knowledge base and keeps it actual: at the start it loads a persisted
index or builds a new one, and while the service runs it can be refreshed from a background thread.
Markdown indexing and semantic search are powered by FAISS + Sentence-Transformers.

## Indexing settings

The parameters of indexing live in `IndexSettings` (`sententia/index/settings.py`). Together with the content of the files they form the identity of an index — a changed parameter means a new index.

| Setting | Type | Default | Description |
|---------|------|---------|-------------|
| `embedder_model` | `str` | `"intfloat/multilingual-e5-base"` | Name of the embedding model on the Hugging Face Hub, or a local path |
| `chunk_size` | `int` | `600` | Number of characters of a chunk. Greater than 0 |
| `chunk_overlap` | `int` | `60` | Number of characters two neighbouring chunks share. Not negative and less than the chunk size |
| `passage_prefix` | `str` | `"passage: "` | Text put before every indexed chunk. May be empty — then no prefix is put before a chunk |
| `query_prefix` | `str` | `"query: "` | Text put before every query. May be empty — then no prefix is put before a query |
| `index_code_blocks` | `bool` | `True` | Whether the content of fenced code blocks stays in the indexed text |

Settings that break the rules are rejected when they are created (`pydantic.ValidationError`): the chunk size must be greater than zero, the overlap must not be negative and must be smaller than the chunk size. The two prefixes may be empty.

In the standalone service these parameters are fed by the settings of the configuration — see [Configuration](configuration.md).

## Creating an Index

```python
from sententia.index import Index, IndexSettings
from sententia.storage import Storage

storage = Storage("/data/markdown")

# in memory — built on creation, never saved
index = Index(storage)

# persistent — one file, loaded when it still matches the files
index = Index(storage, "/data/index.bin", settings=IndexSettings(chunk_size=400))
```

| Parameter     | Type                    | Default | Meaning                                        |
|---------------|-------------------------|---------|------------------------------------------------|
| `storage`     | `Storage`               | —       | Access to the files of the knowledge base      |
| `index_path`  | `str \| None`           | `None`  | File of the persisted index; `None` — in memory |
| `default_top` | `int`                   | `10`    | Results of a search that sets no number        |
| `settings`    | `IndexSettings \| None` | `None`  | Parameters of indexing; `None` — the defaults  |

## What Happens at Creation

| Persisted file                     | Files and settings | Result                      |
|------------------------------------|--------------------|-----------------------------|
| Missing, incomplete, damaged, old  | any                | The index is built and saved |
| Usable                             | Unchanged          | The index is loaded          |
| Usable                             | Changed            | The index is rebuilt and saved |

A persisted index is reused only when it still matches the knowledge base: the content of every file and the
parameters of indexing are compared with what the index was built from. A persisted index of an earlier version of the
service is rebuilt once, at its first start.

The creation ends with one record at INFO — `index built`, `index loaded` or `index rebuilt` — with the number of files
and chunks and the duration.

## Failures at the Start

The service fails fast at the start and keeps running afterwards.

| Situation                                                 | Result                                                        |
|-----------------------------------------------------------|----------------------------------------------------------------|
| The embedding model cannot be loaded                      | `IndexBuildError` naming the model — the service does not start |
| No usable index and the first build fails                 | `IndexBuildError`                                              |
| A usable but stale index is loaded and the build fails    | The service starts on the stale index; the failure is logged at ERROR |
| A save fails                                              | The service starts on the index in memory; `health()` reports `degraded` |

While the service runs, a failed rebuild keeps the index in use, and a failed save is logged and shown by
`health()`. A file that cannot be read or decoded is skipped; one warning names the file and the reason — it is
in neither the fingerprint nor the chunks, so it causes no rebuild.

## Keeping the Index Actual

```python
if index.is_stale():      # compares the files with the index; never waits for a rebuild
    index.refresh()        # rebuilds only when stale

rebuilt = index.refresh()  # True — rebuilt and saved; False — nothing to do or rebuild discarded
```

| Call         | Behaviour                                                                                      |
|--------------|------------------------------------------------------------------------------------------------|
| `is_stale()` | Compares the content of the files and the settings with the identity of the index in use       |
| `refresh()`  | Rebuilds, publishes and — in persistent mode — saves when the index is stale; raises on a failure |

- `refresh()` is safe from a background thread while requests are served. Concurrent calls are serialized.
- When the files change during a rebuild, the result is discarded: `refresh()` returns `False`, the index stays stale
  and the next call rebuilds.
- After a failed save the index in memory stays in use and `refresh()` raises; the next call repeats only the save.

A host that embeds the service decides itself when to refresh. The standalone service hands `refresh` to the
application container as a periodic job: the setting `SENTENTIA_REFRESH_INTERVAL` gives the seconds between the
checks of the index in the background — `60` by default, `0` turns the background refresh off (see
[Configuration](configuration.md)).

## Search

```python
results = index.search("how to set up authentication", top=5)
# [{"text": "...", "source": "docs/auth.md", "score": 0.95}, ...]
```

Results are the nearest chunks whatever their score, sorted by `score` descending (cosine similarity). Results are
not filtered by score: an empty result means an empty index. A search during a rebuild is served from the index in
use and never fails.

## Health

```python
index.health()
# {"status": "ok", "last_save_error": None, "chunks": 156, "stale": False,
#  "checked_at": "2026-12-24T16:33:14+00:00"}
```

| Key               | Meaning                                                       |
|-------------------|---------------------------------------------------------------|
| `status`          | `ok`, or `degraded` while the last save attempt failed        |
| `last_save_error` | `None`, or the text of the last save error                    |
| `chunks`          | Number of chunks of the index in use — `0` means it is empty  |
| `stale`           | Whether the index in use is considered stale                  |
| `checked_at`      | Time of the last staleness check — UTC, ISO 8601              |

The report never waits for a rebuild; `stale` and `checked_at` come from the most recent check.

## Forced Operations

```python
info = index.index_directory()   # {"files": 12, "chunks": 156, "dimensions": 768}
index.save()
loaded = index.load()            # True / False
```

| Call                | Behaviour                                                                         |
|---------------------|-----------------------------------------------------------------------------------|
| `index_directory()` | Rebuilds and publishes without saving                                              |
| `save()`            | Writes the index in use to its file atomically                                    |
| `load()`            | Takes the persisted index as the index in use; `False` when the file is unusable  |

`save()` and `load()` raise `ValueError` in the in-memory mode.

## Rules

- One index file belongs to one process.
- A file that cannot be read or decoded is skipped; a warning names the file.
- An empty directory is a valid knowledge base — it gives an empty index.

# The Index File

How the persisted index is stored. For anyone who moves, backs up or inspects the file of an index, and for the code
that keeps the format.

The persisted index is one file — the file at `index_path`. At any moment it holds either the previous complete index
or the new one.

## Layout

The file is a ZIP archive with three entries:

| Entry           | Content                                                                                    |
|-----------------|--------------------------------------------------------------------------------------------|
| `manifest.json` | Version of the format, identity of the index, number of chunks and number of dimensions   |
| `chunks.json`   | The chunks — the text of every chunk and the path of its file, in the order of the vectors |
| `vectors.bin`   | The vectors, in the form the vector library serializes them                                |

The identity in the manifest has three parts:

| Part     | Content                                                                   |
|----------|---------------------------------------------------------------------------|
| Sources  | For every indexed file: its relative path and the SHA-256 of its bytes    |
| Settings | The parameters of indexing the index was built with                       |
| Versions | The version of the format and the version of the cleaning of the text     |

## When a File Is Read

| File                                      | Result                                                                            |
|-------------------------------------------|-----------------------------------------------------------------------------------|
| Complete, current format, matches         | Loaded                                                                            |
| Complete, current format, does not match  | Loaded, and rebuilt; the service starts on it when the rebuild fails             |
| Missing, incomplete, damaged, old format  | Not read — the index is built and the file is replaced                            |

A file of an earlier layout — an index file with a `*.meta` file next to it — is not read. The `*.meta` file is left on
disk and reported once at INFO.

## Writing

The file is written to a temporary file in the same directory and moved into place in one step. An interrupted or failed
save leaves the previous file complete.

## Rules

- One index file belongs to one process. Two processes on one file stay complete, but the last save wins.
- The file does not open with the tools of the vector library directly.
