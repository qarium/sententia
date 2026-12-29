# Sentence-Transformers — Embedding Generation

## Model

The embedding model is a setting. The default is `intfloat/multilingual-e5-base`: 768 dimensions,
support for Cyrillic and Latin scripts. Another model is given by its name on the Hugging Face Hub
or by a local path.

- The dimension of the vectors follows from the model. 768 is the dimension of the default model,
  not a constant of the service.
- One instance of the model is loaded per process; indexing and queries share it.
- Concurrent `encode()` calls on one instance are not guaranteed to be safe by the library. A
  rebuild that embeds the whole base while requests embed their queries needs a decision of the
  design: serialize the calls — a search then waits for a whole rebuild — or show with the real
  model that they are safe.
- The first load of a model downloads it and needs time and memory. When the model cannot be
  loaded, the service does not start and reports an error that names the model.

## Loading the Model

```python
from sentence_transformers import SentenceTransformer

model = SentenceTransformer("intfloat/multilingual-e5-base")
```

## E5 Prefixes

The E5 models need a prefix on the input text. Without it, search quality drops significantly:

- Documents (indexing): `"passage: "` + text
- Queries (search): `"query: "` + text

Both prefixes are settings with these defaults. They are applied regardless of the selected model
and may be empty.

## Generating Embeddings

```python
# Document batch
texts = ["passage: " + chunk for chunk in chunks]
embeddings = model.encode(texts)
# numpy array, shape (n, 768), dtype float32

# Single query
query_vec = model.encode(["query: " + query])
# numpy array, shape (1, 768), dtype float32
```

`encode` returns a 2D array for a list of texts and a 1D array for one text. A long batch is split
by `batch_size`. The progress bar is shown only when the logger of the library is at INFO or DEBUG;
`show_progress_bar=False` switches it off regardless.

## Normalization

`encode` does not normalize the vectors. Normalize them explicitly before adding to the index and
before a search, so that the inner product equals cosine similarity:

```python
import numpy as np

norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
norms[norms == 0] = 1.0
embeddings = (embeddings / norms).astype("float32")
```

## Result Format

| Call                         | Type          | Shape         |
|------------------------------|---------------|---------------|
| `encode("text")`             | numpy.ndarray | (768,) — 1D   |
| `encode(["text1", "text2"])` | numpy.ndarray | (2, 768) — 2D |
