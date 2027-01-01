"""Knowledge base API request and response models."""

import unicodedata

from pathlib import PurePosixPath
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    field_validator,
)


type RetrievalMethod = Literal[
    "keyword",
    "vector",
    "hybrid",
    "reranked"
]


class DocumentIndexRequest(BaseModel):

    model_config = ConfigDict(extra="forbid")

    filename: str = Field(
        strict=True,
        min_length=1,
        max_length=512
    )

    confirmed: StrictBool = False

    replace_existing: StrictBool = False

    @field_validator("filename")
    @classmethod
    def validate_filename(cls, value: str) -> str:

        path = PurePosixPath(value)

        if (
            not value.strip()
            or path.is_absolute()
            or ".." in path.parts
            or not path.name
            or "\\" in value
            or ":" in value
            or any(
                unicodedata.category(character).startswith("C")
                for character in value
            )
        ):

            raise ValueError("Invalid document filename")

        return value


class DocumentDeleteRequest(BaseModel):

    model_config = ConfigDict(extra="forbid")

    confirmed: StrictBool = False


class KnowledgeSearchRequest(BaseModel):

    model_config = ConfigDict(extra="forbid")

    query: str = Field(
        strict=True,
        min_length=1,
        max_length=2000
    )

    method: RetrievalMethod = "hybrid"

    limit: int = Field(
        default=5,
        strict=True,
        ge=1,
        le=100
    )

    @field_validator("query")
    @classmethod
    def validate_query(cls, value: str) -> str:

        if not value.strip():

            raise ValueError("Search query cannot be blank")

        return value


class DocumentResponse(BaseModel):

    model_config = ConfigDict(
        from_attributes=True,
        extra="forbid"
    )

    document_id: str
    source: str
    title: str
    media_type: str
    sha256: str
    size_bytes: int
    character_count: int
    chunk_count: int
    created_at: str
    schema_version: int


class KnowledgeMatchResponse(BaseModel):

    model_config = ConfigDict(
        from_attributes=True
    )

    document_id: str
    chunk_id: str
    source: str
    index: int
    start: int
    end: int
    score: float
    method: RetrievalMethod
    text: str


class KnowledgeStatsResponse(BaseModel):

    documents: int
    chunks: int
    embeddings: int


class DocumentUploadRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    filename: str = Field(strict=True, min_length=1, max_length=120)
    content_base64: str = Field(strict=True, min_length=4, max_length=349528, repr=False)
    confirmed: StrictBool = False


class KnowledgeChunkResponse(BaseModel):
    document_id: str
    chunk_id: str
    source: str
    start: int
    end: int
    text: str
