# FAISS — Vector Store

Embedding dimension follows from the embedding model: 768 for the default `intfloat/multilingual-e5-base`. dtype: float32 mandatory.

## Index Creation

`IndexFlatIP` computes inner product. When vectors are L2-normalized, inner product equals cosine similarity.

```python
import faiss

index = faiss.IndexFlatIP(768)
```

## L2 Normalization (Mandatory)

Normalize **both** sets — corpus vectors before `index.add()` and queries before `index.search()`:

```python
import numpy as np

norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
norms[norms == 0] = 1.0  # guard against division by zero
embeddings = embeddings / norms  # shape (n, 768), dtype float64 → cast to float32
embeddings = embeddings.astype('float32')
```

## Adding Vectors

```python
norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
norms[norms == 0] = 1.0
embeddings = (embeddings / norms).astype('float32')
index.add(embeddings)
# index.ntotal — number of added vectors
```

## Top-N Search

```python
q_norms = np.linalg.norm(query_vector, axis=1, keepdims=True)
q_norms[q_norms == 0] = 1.0
query_vector = (query_vector / q_norms).astype('float32')

distances, indices = index.search(query_vector, top)
# distances: shape (1, top) — cosine similarity [0..1]
# indices:   shape (1, top) — positional indices

results = []
for i in range(len(indices[0])):
    idx = int(indices[0][i])
    if idx < 0:          # FAISS returns -1 if results < top
        break
    results.append({
        "text": chunks[idx]["text"],
        "source": chunks[idx]["source"],
        "score": float(distances[0][i]),
    })
```

## Saving and Loading

FAISS stores only vectors. In this project the vectors, the chunks, the identity of the index and
the version of the format live together in **one file** — the file at `index_path`. There is no
separate metadata file; a `*.meta` file of an earlier version is not read.

The file is written to a temporary file in the same directory and moved into place with an atomic
rename (`os.replace`). At any moment the file on disk is either the previous complete index or the
new one.

The file does not have to open with FAISS tools directly. To embed the vectors into a container,
serialize the index in memory:

```python
import faiss

data = faiss.serialize_index(index)      # numpy uint8 array
index = faiss.deserialize_index(data)    # the same index back
```

`serialize_index` and `deserialize_index` exist in FAISS 1.7.2 — the oldest release with wheels for
Python >=3.10 — and in the later ones. The layout inside the file is a decision of the design; a
`zipfile` archive is one of the options.

## Concurrent Access

An index is not modified after it is published. A rebuild builds a new index object, and the new
one replaces the old in a single step — a search works with either the previous or the new index,
never with a mixture.