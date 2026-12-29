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
