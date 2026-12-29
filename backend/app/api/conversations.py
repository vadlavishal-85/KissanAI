"""Persistent Ask AI conversation history & context-aware chat endpoints.

Security & ownership model:
- KisanAI currently uses a local demo UI without real backend authentication.
- Conversations are isolated per validated `X-Guest-Session-Id` header (never treated
  as authenticated user identity). Every read, write, and delete checks `owner_id`.
- Schema uses `owner_id` + `owner_type` so real farmer accounts can link cleanly later.
"""

import re
from typing import List, Optional

from fastapi import APIRouter, Header, HTTPException, Query
from starlette.concurrency import run_in_threadpool

from ..core.config import settings
from ..schemas.ask_ai import AskLanguage
from ..schemas.common import APIResponse, ErrorResponse
from ..schemas.conversation import (
    ConversationDetailData,
    ConversationSummary,
    CreateConversationRequest,
    DeleteConversationResult,
    SendMessageRequest,
    SendMessageResponseData,
)
from ..services.ask_ai_service import answer_general_question
from ..services.conversation_memory_service import (
    ConversationContextBundle,
    build_conversation_context,
    retrieve_safe_evidence_for_chat,
)
from ..services.conversation_store import (
    clear_owner_conversations,
    create_conversation,
    delete_conversation,
    get_conversation_detail,
    list_conversations,
    save_exchange,
)

router = APIRouter(tags=["Conversations"])

_SESSION_ID_RE = re.compile(r"^[A-Za-z0-9_-]{12,128}$")


def _require_owner_id(x_guest_session_id: Optional[str]) -> str:
    sid = (x_guest_session_id or "").strip()
    if not sid or not _SESSION_ID_RE.match(sid):
        raise HTTPException(
            status_code=400,
            detail="Missing or invalid X-Guest-Session-Id header (12-128 alphanumeric/hyphen/underscore chars).",
        )
    return sid


@router.post(
    "/conversations",
    response_model=APIResponse[ConversationSummary],
    summary="Create a new persistent Ask AI conversation",
    responses={400: {"model": ErrorResponse, "description": "Invalid guest session ID."}},
)
async def create_new_conversation(
    request: CreateConversationRequest,
    x_guest_session_id: Optional[str] = Header(default=None),
) -> APIResponse[ConversationSummary]:
    owner_id = _require_owner_id(x_guest_session_id)
    summary = await run_in_threadpool(
        create_conversation,
        owner_id=owner_id,
        owner_type="guest",
        title=request.title,
        language=request.language,
        cfg=settings,
    )
    return APIResponse(status="success", message="Conversation created.", data=summary)


@router.get(
    "/conversations",
    response_model=APIResponse[List[ConversationSummary]],
    summary="List conversations belonging to the current guest session",
    responses={400: {"model": ErrorResponse, "description": "Invalid guest session ID."}},
)
async def get_conversations(
    q: Optional[str] = Query(default=None, max_length=200),
    limit: int = Query(default=50, ge=1, le=100),
    x_guest_session_id: Optional[str] = Header(default=None),
) -> APIResponse[List[ConversationSummary]]:
    owner_id = _require_owner_id(x_guest_session_id)
    items = await run_in_threadpool(
        list_conversations,
        owner_id=owner_id,
        search=q,
        limit=limit,
        cfg=settings,
    )
    return APIResponse(
        status="success",
        message=f"Found {len(items)} conversation(s).",
        data=items,
    )


@router.get(
    "/conversations/{conversation_id}",
    response_model=APIResponse[ConversationDetailData],
    summary="Retrieve a conversation and all its messages in order",
    responses={
        400: {"model": ErrorResponse, "description": "Invalid guest session ID."},
        404: {"model": ErrorResponse, "description": "Conversation not found for this session."},
    },
)
async def get_single_conversation(
    conversation_id: str,
    x_guest_session_id: Optional[str] = Header(default=None),
) -> APIResponse[ConversationDetailData]:
    owner_id = _require_owner_id(x_guest_session_id)
    detail = await run_in_threadpool(
        get_conversation_detail,
        conversation_id=conversation_id,
        owner_id=owner_id,
        cfg=settings,
    )
    if detail is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return APIResponse(status="success", message="Conversation loaded.", data=detail)


@router.post(
    "/conversations/{conversation_id}/messages",
    response_model=APIResponse[SendMessageResponseData],
    summary="Send a message with persistent memory and safe_v2 RAG context",
    responses={
        400: {"model": ErrorResponse, "description": "Invalid guest session ID."},
        404: {"model": ErrorResponse, "description": "Conversation not found for this session."},
        422: {"model": ErrorResponse, "description": "Invalid message body."},
    },
)
async def send_conversation_message(
    conversation_id: str,
    request: SendMessageRequest,
    x_guest_session_id: Optional[str] = Header(default=None),
) -> APIResponse[SendMessageResponseData]:
    owner_id = _require_owner_id(x_guest_session_id)
    lang: AskLanguage = request.language

    # 1. Load conversation memory + rolling summary (verifies ownership!).
    ctx = await run_in_threadpool(
        build_conversation_context,
        conversation_id=conversation_id,
        owner_id=owner_id,
        latest_query=request.query,
        cfg=settings,
    )
    if ctx is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")

    # 2. Retrieve approved evidence from existing E5 + ChromaDB safe_v2 pipeline.
    ev_snippets, ev_sources = await run_in_threadpool(
        retrieve_safe_evidence_for_chat,
        retrieval_query=ctx.retrieval_query,
        top_k=3,
    )
    enriched_ctx = ConversationContextBundle(
        memory_summary=ctx.memory_summary,
        recent_turns=ctx.recent_turns,
        retrieval_query=ctx.retrieval_query,
        approved_evidence=ev_snippets,
        evidence_sources=ev_sources,
    )

    # 3. Generate context-aware response (Gemini -> safety checks -> Sarvam translation).
    answer = await answer_general_question(
        query=request.query,
        language=lang,
        cfg=settings,
        conversation_context=enriched_ctx,
    )

    # 4. Persist both farmer question and KisanAI reply atomically in SQLite.
    saved = await run_in_threadpool(
        save_exchange,
        conversation_id=conversation_id,
        owner_id=owner_id,
        user_query=request.query,
        language=lang,
        response=answer,
        cfg=settings,
    )
    if saved is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")

    summary, user_msg, asst_msg = saved
    return APIResponse(
        status="success",
        message=answer.message,
        data=SendMessageResponseData(
            conversation=summary,
            user_message=user_msg,
            assistant_message=asst_msg,
            response=answer,
        ),
    )


@router.delete(
    "/conversations/{conversation_id}",
    response_model=APIResponse[DeleteConversationResult],
    summary="Delete a single conversation and all its messages",
    responses={
        400: {"model": ErrorResponse, "description": "Invalid guest session ID."},
        404: {"model": ErrorResponse, "description": "Conversation not found for this session."},
    },
)
async def remove_single_conversation(
    conversation_id: str,
    x_guest_session_id: Optional[str] = Header(default=None),
) -> APIResponse[DeleteConversationResult]:
    owner_id = _require_owner_id(x_guest_session_id)
    deleted = await run_in_threadpool(
        delete_conversation,
        conversation_id=conversation_id,
        owner_id=owner_id,
        cfg=settings,
    )
    if not deleted:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return APIResponse(
        status="success",
        message="Conversation deleted.",
        data=DeleteConversationResult(deleted_count=1, message="Conversation deleted."),
    )


@router.delete(
    "/conversations",
    response_model=APIResponse[DeleteConversationResult],
    summary="Clear all conversations belonging to the current guest session",
    responses={400: {"model": ErrorResponse, "description": "Invalid guest session ID."}},
)
async def clear_all_conversations(
    x_guest_session_id: Optional[str] = Header(default=None),
) -> APIResponse[DeleteConversationResult]:
    owner_id = _require_owner_id(x_guest_session_id)
    count = await run_in_threadpool(
        clear_owner_conversations,
        owner_id=owner_id,
        cfg=settings,
    )
    return APIResponse(
        status="success",
        message=f"Cleared {count} conversation(s).",
        data=DeleteConversationResult(
            deleted_count=count,
            message=f"Cleared {count} conversation(s).",
        ),
    )
