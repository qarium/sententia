# Indexing & Search

Markdown file indexing and semantic search powered by FAISS + Sentence-Transformers.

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

## Creation

### Persistent mode

```python
from sententia.storage import Storage
from sententia.index import Index

storage = Storage("/path/to/markdown/docs")
index = Index(storage, "/path/to/index.faiss")
```

On creation, the index is loaded from the file if it exists.

### In-memory mode

```python
from sententia.storage import Storage
from sententia.index import Index

storage = Storage("/path/to/markdown/docs")
index = Index(storage)
```

The index is built from scratch each time. `save()` and `load()` are unavailable.

## Constructor Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `storage` | `Storage` | — | File storage instance |
| `index_path` | `str \| None` | `None` | Path to index file. `None` for in-memory |
| `default_top` | `int` | `10` | Default number of search results |

## Indexing

```python
info = index.index_directory()
# {"files": 12, "chunks": 156, "dimensions": 768}
```

Algorithm:

1. Get file list and read content
2. Strip Markdown markup (code blocks, images, links, headings)
3. Split text into chunks with overlap
4. Add `"passage: "` prefix to each chunk (E5 model requirement)
5. Generate embeddings and normalize vectors
6. Create FAISS index (`IndexFlatIP`)

## Search

```python
results = index.search("how to set up authentication", top=5)
# [{"text": "...", "source": "docs/auth.md", "score": 0.95}, ...]
```

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `query` | `str` | — | Search query text (auto-prefixed with `"query: "`) |
| `top` | `int \| None` | `default_top` | Number of results |

Results are sorted by `score` descending (cosine similarity).

## Save & Load

```python
# Save index to disk (persistent mode only)
index.save()

# Load index from disk
loaded = index.load()  # True / False
```

!!! warning "In-memory mode"
    `save()` and `load()` raise an error when `index_path` is `None`.