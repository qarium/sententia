# Reading Files

How the service reaches the Markdown files of a knowledge base. For the code that indexes the files and for the code
that reads a file on request of a client.

## Creating a Storage

```python
from sententia.storage import Storage

storage = Storage("/data/markdown")
storage = Storage("/data/markdown", exclude_dir_suffixes=[".git", ".obsidian", ".next", ".prev"])
```

| Argument               | Meaning                                                                  |
|------------------------|--------------------------------------------------------------------------|
| `directory_path`       | Absolute path to the root directory of the knowledge base                |
| `exclude_dir_suffixes` | Suffixes of directory names; `None` or empty — no directory is excluded |

## The Knowledge Base

The knowledge base is every `.md` file under the root directory, outside the excluded directories.

- A directory at any depth whose name ends with one of the suffixes is excluded with all of its content:
  `notes/.obsidian/`, `site/.next/`.
- A file is never matched by suffix: `wiki.next.md` is a regular file.
- A directory reached through a symbolic link is not entered. A link to a `.md` file inside the root is a regular
  file; a link to a file outside the root is not found.
- Text is UTF-8; the encoding is not detected.

```python
storage.exclude_dir_suffixes
# [".git", ".obsidian", ".next", ".prev"]
```

## Listing Files

```python
files = storage.list_files()
# ["docs/auth.md", "docs/setup.md", "guide.md"]
```

Relative paths of every file of the knowledge base.

## Reading a File as Text

```python
content = storage.read_file("docs/auth.md")
# {"text": "# Authentication\n...", "source": "docs/auth.md"}
```

`file_path` is a relative path inside the root directory. The path may not escape the root.

| Situation                                                      | Result                            |
|----------------------------------------------------------------|-----------------------------------|
| The file is in the knowledge base and can be read              | `{"text": ..., "source": ...}`    |
| The file is missing, outside the root or in an excluded directory | `FileNotFoundError`            |
| The file cannot be read                                        | `PermissionError`                 |
| The bytes are not valid UTF-8                                  | `UnicodeDecodeError`              |

## Reading the Bytes of a File

```python
data = storage.read_bytes("docs/auth.md")
# b"# Authentication\n..."
```

The raw bytes identify the content of a file — a fingerprint of the knowledge base is computed from them. The errors
are those of `read_file`.

The cell never skips a file on its own: a caller that can go on without a file catches the error and decides.
