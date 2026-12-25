"""Evidence-grounded agricultural knowledge retrieval endpoint."""

from fastapi import APIRouter, HTTPException
from starlette.concurrency import run_in_threadpool

from ..schemas.common import APIResponse, ErrorResponse
from ..schemas.retrieval import RetrievalData, RetrievalRequest
from ..services.retrieval_service import RetrievalServiceError, retrieve_evidence

router = APIRouter(tags=["Retrieval"])


@router.post(
    "/retrieve",
    response_model=APIResponse[RetrievalData],
    summary="Retrieve evidence-grounded agricultural knowledge chunks",
    description=(
        "Embeds the submitted query with the configured multilingual E5 model and "
        "retrieves relevant agricultural knowledge chunks from ChromaDB using cosine "
        "similarity and optional official tomato disease class filtering. "
        "No LLM generation or translation is performed in this phase."
    ),
    responses={
        422: {"model": ErrorResponse, "description": "Invalid query, class_index, or top_k."},
        500: {"model": ErrorResponse, "description": "Unexpected retrieval error."},
        503: {
            "model": ErrorResponse,
            "description": "Embedding model or vector index unavailable.",
        },
    },
)
async def retrieve_knowledge(request: RetrievalRequest) -> APIResponse[RetrievalData]:
    """Retrieve traceable evidence chunks for an agricultural query."""
    try:
        data = await run_in_threadpool(retrieve_evidence, request)
    except RetrievalServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    return APIResponse(
        status="success",
        message=data.message,
        data=data,
    )
