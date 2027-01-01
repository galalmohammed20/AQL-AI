"""Authenticated knowledge base management endpoints."""

import sqlite3
import base64
import binascii

from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Response,
)

from backend.app.api.dependencies import get_container
from backend.app.core.container import ApplicationContainer
from backend.app.security.api_auth import require_api_key

from backend.app.rag.knowledge_base import (
    KnowledgeBaseService,
)

from backend.app.api.schemas.knowledge import (
    DocumentIndexRequest,
    DocumentDeleteRequest,
    KnowledgeSearchRequest,
    DocumentResponse,
    KnowledgeMatchResponse,
    KnowledgeStatsResponse,
    DocumentUploadRequest,
    KnowledgeChunkResponse,
)


router = APIRouter(
    prefix="/api/v1/knowledge",
    tags=["Knowledge Base"],
    dependencies=[Depends(require_api_key)]
)


def get_knowledge_service(
    container: Annotated[
        ApplicationContainer,
        Depends(get_container)
    ]
) -> KnowledgeBaseService:

    if container.knowledge_service is None:

        raise HTTPException(
            503,
            "Knowledge base is unavailable"
        )

    return container.knowledge_service


KnowledgeDependency = Annotated[
    KnowledgeBaseService,
    Depends(get_knowledge_service)
]


def protect_response(response: Response) -> None:

    response.headers["Cache-Control"] = "no-store"


@router.post(
    "/documents",
    response_model=DocumentResponse,
    status_code=201
)
def index_document(
    payload: DocumentIndexRequest,
    response: Response,
    service: KnowledgeDependency,
):

    if payload.confirmed is not True:

        raise HTTPException(
            403,
            "Explicit indexing confirmation required"
        )

    try:

        document = service.index_document(
            payload.filename,
            replace_existing=payload.replace_existing
        )

    except ValueError:

        raise HTTPException(
            422,
            "Unable to index document"
        ) from None

    except sqlite3.Error:

        raise HTTPException(
            503,
            "Knowledge database unavailable"
        ) from None

    protect_response(response)

    response.headers["Location"] = (
        "/api/v1/knowledge/documents/"
        + document.document_id
    )

    return DocumentResponse.model_validate(document)


@router.get(
    "/documents",
    response_model=list[DocumentResponse]
)
def list_documents(
    response: Response,
    service: KnowledgeDependency,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=1000000)] = 0,
):

    documents = service.list_documents(
        limit=limit,
        offset=offset
    )

    protect_response(response)

    return [
        DocumentResponse.model_validate(document)
        for document in documents
    ]


@router.get(
    "/documents/{document_id}",
    response_model=DocumentResponse
)
def get_document(
    document_id: str,
    response: Response,
    service: KnowledgeDependency,
):

    try:

        document = service.get_document(
            document_id
        )

    except KeyError:

        raise HTTPException(
            404,
            "Document not found"
        ) from None

    except ValueError:

        raise HTTPException(
            422,
            "Invalid document identifier"
        ) from None

    protect_response(response)

    return DocumentResponse.model_validate(document)


@router.delete(
    "/documents/{document_id}",
    status_code=204
)
def delete_document(
    document_id: str,
    payload: DocumentDeleteRequest,
    service: KnowledgeDependency,
):

    if payload.confirmed is not True:

        raise HTTPException(
            403,
            "Explicit deletion confirmation required"
        )

    try:

        service.delete_document(
            document_id,
            confirmed=True
        )

    except KeyError:

        raise HTTPException(
            404,
            "Document not found"
        ) from None

    except ValueError:

        raise HTTPException(
            422,
            "Invalid document identifier"
        ) from None

    return Response(
        status_code=204,
        headers={"Cache-Control": "no-store"}
    )


@router.post(
    "/search",
    response_model=list[KnowledgeMatchResponse]
)
def search_knowledge(
    payload: KnowledgeSearchRequest,
    response: Response,
    service: KnowledgeDependency,
):

    try:

        results = service.search(
            payload.query,
            method=payload.method,
            limit=payload.limit
        )

    except ValueError:

        raise HTTPException(
            422,
            "Invalid knowledge search"
        ) from None

    protect_response(response)

    return [
        KnowledgeMatchResponse.model_validate(hit)
        for hit in results
    ]


@router.get(
    "/stats",
    response_model=KnowledgeStatsResponse
)
def knowledge_stats(
    response: Response,
    service: KnowledgeDependency,
):

    protect_response(response)

    return KnowledgeStatsResponse(
        **service.stats()
    )

@router.post("/documents/upload", response_model=DocumentResponse, status_code=201)
def upload_document(
    payload: DocumentUploadRequest,
    response: Response,
    service: KnowledgeDependency,
):
    if not payload.confirmed:
        raise HTTPException(403, "Explicit upload confirmation required")
    try:
        content = base64.b64decode(payload.content_base64, validate=True)
        document = service.upload_document(payload.filename, content)
    except (ValueError, binascii.Error):
        raise HTTPException(422, "Invalid uploaded text document") from None
    except sqlite3.Error:
        raise HTTPException(503, "Knowledge database unavailable") from None
    protect_response(response)
    response.headers["Location"] = "/api/v1/knowledge/documents/" + document.document_id
    return DocumentResponse.model_validate(document)


@router.get("/documents/{document_id}/chunks/{chunk_id}", response_model=KnowledgeChunkResponse)
def get_document_chunk(
    document_id: str,
    chunk_id: str,
    response: Response,
    service: KnowledgeDependency,
):
    try:
        chunk = service.get_chunk(document_id, chunk_id)
    except KeyError:
        raise HTTPException(404, "Source chunk not found") from None
    except ValueError:
        raise HTTPException(422, "Invalid source identifier") from None
    protect_response(response)
    return KnowledgeChunkResponse.model_validate(chunk)
