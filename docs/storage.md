# Storage

File storage — the boundary of the knowledge base: it decides which files belong to the
base and gives their content to the rest of the service. Every access to a file goes through
this cell — for indexing and for reading on request of a client.

## Creation

```python
from sententia.storage import Storage

storage = Storage("/path/to/markdown/docs")
```

The constructor takes a path to the root directory of the knowledge base and, optionally, the
suffixes of the excluded directory names:

```python
storage = Storage("/path/to/markdown/docs", [".git", ".obsidian", ".next", ".prev"])
```

`exclude_dir_suffixes` mirrors the constructor parameter; `None` and an empty list exclude
nothing. The storage is immutable after its creation — safe for every thread.

## Directory Exclusions

A directory at any depth whose name ends with one of the suffixes does not belong to the
knowledge base, with all of its content. The suffixes commonly hide service directories that
live inside a notes tree:

```python
storage = Storage("/data/notes", [".git", ".obsidian", ".next", ".prev"])
```

- `notes/.obsidian/workspace.md` is outside the base, `notes/workspace.md` belongs to it
- the root directory itself is never excluded — only directories below it are

A file is never matched by a suffix: a name such as `wiki.next.md` is a regular file that
belongs to the base.

## Matching Rule

One rule of membership serves the listing and the reading, so the index and the `files`
adapters see the same knowledge base. A candidate is inside when:

1. its resolved path is under the root — a path never escapes the root directory
2. no directory of it, except its file name, ends with an excluded suffix

## List Files

```python
files = storage.list_files()
# ["docs/auth.md", "docs/setup.md", "guide.md"]
```

Returns the sorted relative paths of every `.md` file of the base, outside the excluded
directories. The extension is compared exactly (`.md`), so `NOTE.MD` is neither listed nor
readable.

## Read File

```python
content = storage.read_file("docs/auth.md")
# {"text": "# Authentication\n...", "source": "docs/auth.md"}
```

`text` is the file decoded as UTF-8 — the encoding is not detected; `source` is the relative
path as reached. `read_bytes` gives the raw bytes of a file without decoding.

## Symbolic Links

- a directory reached through a symbolic link is not entered
- a link to a file inside the root is a regular file, reached by the link's own path
- a link to a file outside the root is not found

## Errors of File Access

| Error | When |
|-------|------|
| `FileNotFoundError` | The file is missing, outside the base, inside an excluded directory or has another extension — `File not found: <path>` |
| `PermissionError` | The file cannot be read — `Access denied: <path>` |
| `UnicodeDecodeError` | The bytes of the file are not valid UTF-8 (only `read_file`; the bytes stay readable through `read_bytes`) |

## Usage with Index

Storage is passed to Index on creation:

```python
storage = Storage("/data/markdown")
index = Index(storage, "/data/index.faiss")
```
