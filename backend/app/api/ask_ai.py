"""General agricultural Ask AI endpoint (POST /api/v1/ask)."""

from fastapi import APIRouter

from ..schemas.ask_ai import AskAIRequest, AskAIResponseData
from ..schemas.common import APIResponse
from ..services.ask_ai_service import answer_general_question

router = APIRouter(tags=["Ask AI"])


@router.post(
    "/ask",
    response_model=APIResponse[AskAIResponseData],
    summary="Answer general farming questions concisely in EN, HI, or TE",
)
async def ask_farming_assistant(request: AskAIRequest) -> APIResponse[AskAIResponseData]:
    """Handle general agricultural questions with live-data routing and configured Gemini."""
    data = await answer_general_question(query=request.query, language=request.language)
    return APIResponse(
        status="success",
        message=data.message,
        data=data,
    )
