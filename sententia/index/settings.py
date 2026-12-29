from __future__ import annotations

from pydantic import BaseModel, ConfigDict, field_validator, model_validator


class IndexSettings(BaseModel):
    """Parameters of indexing; together with the content of the files they form the identity of an index."""

    model_config = ConfigDict(kw_only=True)

    embedder_model: str = "intfloat/multilingual-e5-base"
    chunk_size: int = 600
    chunk_overlap: int = 60
    passage_prefix: str = "passage: "
    query_prefix: str = "query: "
    index_code_blocks: bool = True

    @field_validator("chunk_size")
    @classmethod
    def _chunk_size_is_positive(cls, value: int) -> int:
        """Require a chunk size greater than zero."""
        if value <= 0:
            raise ValueError("chunk_size must be greater than 0")

        return value

    @field_validator("chunk_overlap")
    @classmethod
    def _chunk_overlap_is_not_negative(cls, value: int) -> int:
        """Require an overlap that is not negative."""
        if value < 0:
            raise ValueError("chunk_overlap must not be negative")

        return value

    @model_validator(mode="after")
    def _overlap_is_smaller_than_chunk(self) -> IndexSettings:
        """Require the overlap to be smaller than the chunk size."""
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("chunk_overlap must be smaller than chunk_size")

        return self
