from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class IndexSettings(BaseModel):
    """Parameters of indexing; together with the content of the files they form the identity of an index."""

    model_config = ConfigDict(kw_only=True)

    embedder_model: str = "intfloat/multilingual-e5-base"
    chunk_size: int = 600
    chunk_overlap: int = 60
    passage_prefix: str = "passage: "
    query_prefix: str = "query: "
    index_code_blocks: bool = True
