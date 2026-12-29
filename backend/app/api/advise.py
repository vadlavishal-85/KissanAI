"""Evidence-grounded LLM advisory endpoints (Phase 5, Step 2)."""

from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from starlette.concurrency import run_in_threadpool

from ..core.config import settings
from ..schemas.common import APIResponse, ErrorResponse
from ..schemas.llm_advisory import (
    AdviseRequest,
    AdvisoryResponseData,
    RequestedLanguage,
)
from ..schemas.retrieval import RetrievalRequest
from ..services.advisory_service import analyze_leaf_image
from ..services.llm_advisory_service import generate_grounded_advisory
from ..services.prediction_service import ImageValidationError, PredictionServiceError
from ..services.retrieval_service import RetrievalServiceError, retrieve_evidence
from .predict import _read_bounded_upload

router = APIRouter(tags=["Advisory"])


@router.post(
    "/advise",
    response_model=APIResponse[AdvisoryResponseData],
    summary="Text-only evidence-grounded agricultural advisory",
    description=(
        "Runs the existing retrieval and OOD safeguards, checks the fail-closed central LLM "
        "entry guard, and generates a structured advisory strictly from approved evidence "
        "when LLM_PROVIDER is enabled. Defaults to 'disabled' safely."
    ),
    responses={
        422: {"model": ErrorResponse, "description": "Invalid query, class_index, top_k, or language."},
        500: {"model": ErrorResponse, "description": "Unexpected advisory error."},
        503: {"model": ErrorResponse, "description": "Embedding model or vector index unavailable."},
    },
)
async def advise_text_only(request: AdviseRequest) -> APIResponse[AdvisoryResponseData]:
    """Retrieve approved evidence and conditionally generate a grounded advisory."""
    try:
        retrieval_data = await run_in_threadpool(
            retrieve_evidence,
            RetrievalRequest(
                query=request.query,
                class_index=request.class_index,
                top_k=request.top_k,
            ),
        )
    except RetrievalServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    result = await generate_grounded_advisory(
        query=request.query,
        retrieval=retrieval_data,
        requested_language=request.language,
        is_image_flow=False,
        prediction=None,
        supported_class=None,
        requested_class_index=request.class_index,
    )
    return APIResponse(
        status="success",
        message=f"Advisory request completed with status '{result.status}'.",
        data=result,
    )


@router.post(
    "/analyze-and-advise",
    response_model=APIResponse[AdvisoryResponseData],
    summary="Image prediction, evidence retrieval, and conditional LLM advisory",
    description=(
        "Reuses the full existing /api/v1/analyze pipeline (file validation, image quality, "
        "optional domain gate, EfficientNet-B0, uncertainty assessment, class-support check, "
        "query OOD gate, and safe_v2 retrieval) and invokes the LLM only if all central "
        "entry-guard conditions pass. Clients cannot override the server-predicted class index."
    ),
    responses={
        400: {"model": ErrorResponse, "description": "Invalid, empty, or corrupted image."},
        413: {"model": ErrorResponse, "description": "Uploaded file exceeds size limit."},
        415: {"model": ErrorResponse, "description": "Unsupported image format."},
        422: {"model": ErrorResponse, "description": "Unusable image quality or invalid parameter."},
        500: {"model": ErrorResponse, "description": "Unexpected prediction or retrieval error."},
        503: {"model": ErrorResponse, "description": "Model checkpoint, embeddings, or index unavailable."},
    },
)
async def analyze_and_advise(
    file: UploadFile = File(..., description="Tomato leaf image file (JPEG, PNG, WEBP, BMP)."),
    query: Optional[str] = Form(
        default=None,
        max_length=1000,
        description="Optional agricultural question (English, Hindi, Telugu, or code-mixed).",
    ),
    top_k: Optional[int] = Form(
        default=None,
        ge=1,
        le=settings.RETRIEVAL_MAX_TOP_K,
        description="Optional maximum number of evidence chunks to retrieve (1-10).",
    ),
    language: RequestedLanguage = Form(
        default="auto",
        description="Requested response language: 'auto', 'en', 'hi', or 'te'.",
    ),
) -> APIResponse[AdvisoryResponseData]:
    """Run existing analysis workflow followed by fail-closed LLM advisory generation."""
    try:
        file_bytes = await _read_bounded_upload(file, max_bytes=settings.max_upload_size_bytes)
        analysis = await run_in_threadpool(
            analyze_leaf_image,
            file_bytes=file_bytes,
            filename=file.filename,
            content_type=file.content_type,
            query=query,
            top_k=top_k,
        )
    except ImageValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    except PredictionServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    except RetrievalServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    finally:
        await file.close()

    result = await generate_grounded_advisory(
        query=analysis.query_used,
        retrieval=analysis.retrieval,
        requested_language=language,
        is_image_flow=True,
        prediction=analysis.prediction,
        supported_class=analysis.supported_class,
        requested_class_index=analysis.prediction.prediction.class_index,
    )
    return APIResponse(
        status="success",
        message=f"Analyze-and-advise completed with status '{result.status}'.",
        data=result,
    )
