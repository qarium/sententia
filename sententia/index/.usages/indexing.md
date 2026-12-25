# Indexing the Knowledge Base

How to create an index and keep it actual. For the code that assembles the service and for a host that embeds Sententia
as a library.

`Index` holds one index of the knowledge base and keeps it actual: at the start it loads a persisted index or builds a
new one, and while the service runs it can be refreshed from a background thread.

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

| Situation                                                 | Result                                                        |
|-----------------------------------------------------------|----------------------------------------------------------------|
| The embedding model cannot be loaded                      | `IndexBuildError` naming the model — the service does not start |
| No usable index and the first build fails                 | `IndexBuildError`                                              |
| A usable but stale index is loaded and the build fails    | The service starts on the stale index; the failure is logged at ERROR |
| A save fails                                              | The service starts on the index in memory; `health()` reports `degraded` |

## Index Settings

```python
settings = IndexSettings(chunk_size=400, chunk_overlap=40, index_code_blocks=False)
```

| Property            | Default                           | Meaning                                          |
|---------------------|-----------------------------------|--------------------------------------------------|
| `embedder_model`    | `"intfloat/multilingual-e5-base"` | Model on the Hugging Face Hub, or a local path   |
| `chunk_size`        | `600`                             | Characters per chunk                             |
| `chunk_overlap`     | `60`                              | Characters shared by neighbouring chunks         |
| `passage_prefix`    | `"passage: "`                     | Put before every indexed chunk                   |
| `query_prefix`      | `"query: "`                       | Put before every query                           |
| `index_code_blocks` | `True`                            | Content of code blocks stays in the indexed text |

Every parameter is part of the identity of the index — a changed parameter causes exactly one rebuild.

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
application container as a periodic job.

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
