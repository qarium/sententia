# FilesResource — REST File Resource

## Purpose

`FilesResource` is the REST adapter of the file access (GET /files/{path:path}). It reads one file of the knowledge
base and returns a `FileResponse`.

## Usage

```python
from sententia.api.files import FilesResource
from sententia.storage import Storage

resource = FilesResource(storage=Storage(directory_path="/data/docs"))
result = resource.get(path="docs/auth.md")
# result.text — the file contents
# result.source — the file path
```

## Error Handling

| Failure                                     | Status |
|---------------------------------------------|--------|
| The file is not found or cannot be decoded  | 404    |
| The file cannot be read                     | 403    |
| The path leaves the root directory          | 404    |
| The file is inside an excluded directory    | 404    |

Every request writes one record at INFO with the operation `files`, the path and the duration; a failed request adds
the name of the failure.

## Rules

- The resource holds no business logic: it reads the file through the storage and converts the content.
- Only `.md` files inside the knowledge base are served.
