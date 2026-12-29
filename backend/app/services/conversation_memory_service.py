"""Context-aware conversation memory and safe_v2 RAG augmentation for KisanAI.

Key principles:
- Conversation memory helps Gemini understand follow-up references across turns
  (e.g., "brown spots too" referring to previously mentioned tomato leaves).
- Memory summaries are ALWAYS labeled as conversational context ONLY — NEVER treated
  as verified agricultural evidence.
- RAG evidence is always retrieved freshly from ChromaDB `kisanai_tomato_kb_safe_v2`
  via the existing `retrieve_evidence()` pipeline; unsupported/OOD chunks are dropped.
"""

import logging
import re
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from ..core.config import Settings, settings as default_settings
from ..schemas.ask_ai import AskSource
from ..schemas.retrieval import RetrievalRequest, RetrievedEvidence
from .conversation_store import get_conversation_memory_rows, update_memory_summary
from .retrieval_service import RetrievalServiceError, retrieve_evidence

logger = logging.getLogger(__name__)

_FOLLOW_UP_MAX_WORDS = 9
_MAX_SUMMARY_CHARS = 1500
_MAX_TURN_CHARS = 360

_SYMPTOM_KEYWORDS = re.compile(
    r"\b(yellow|brown|black|spot|blight|curl|wilt|mite|virus|mold|rot|leaf|leaves|stem|fruit|soil|water|irrigat|fertiliz|compost|weed|pest)\w*\b|"
    r"పసుపు|గోధుమ|మచ్చ|తెగులు|ఆకు|ఆకులు|మట్టి|నీరు|ఎరువు|పురుగు|"
    r"पीला|पीले|भूरा|भूरे|धब्ब|रोग|पत्त|मिट्टी|पानी|सिंचाई|खाद|कीट",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ApprovedEvidenceSnippet:
    chunk_id: str
    source_id: str
    source_title: str
    section_or_page: str
    source_url: Optional[str]
    text: str


@dataclass(frozen=True)
class ConversationContextBundle:
    """Bounded, non-evidence conversation context handed to Gemini."""

    memory_summary: Optional[str] = None
    recent_turns: List[Tuple[str, str, str]] = field(default_factory=list)  # (role, language, content)
    retrieval_query: str = ""
    approved_evidence: List[ApprovedEvidenceSnippet] = field(default_factory=list)
    evidence_sources: List[AskSource] = field(default_factory=list)


def _trim(text: str, limit: int) -> str:
    clean = re.sub(r"\s+", " ", (text or "").strip())
    if len(clean) <= limit:
        return clean
    return clean[: limit - 1].rstrip() + "…"


def _build_rolling_summary(existing_summary: Optional[str], older_rows: list) -> str:
    """Deterministically summarize older turns preserving crop, symptoms, observations, and advice."""
    lines: List[str] = []
    if existing_summary and existing_summary.strip():
        lines.append(existing_summary.strip())

    user_notes: List[str] = []
    advice_notes: List[str] = []
    crops_and_symptoms: List[str] = []

    for r in older_rows:
        role = r["role"]
        lang = r["language"]
        content = _trim(str(r["message_content"]), 200)
        if role == "user":
            user_notes.append(f"[{lang}] {content}")
            for m in _SYMPTOM_KEYWORDS.findall(content):
                tok = m.lower()
                if tok not in crops_and_symptoms:
                    crops_and_symptoms.append(tok)
        elif role == "assistant" and r["response_status"] == "answered":
            first_line = _trim(content.split("\n")[0], 180)
            if first_line:
                advice_notes.append(f"[{lang}] {first_line}")

    if crops_and_symptoms:
        lines.append(f"Reported crop/symptoms/topics: {', '.join(crops_and_symptoms[:12])}")
    if user_notes:
        lines.append(f"Earlier farmer notes: {' | '.join(user_notes[-4:])}")
    if advice_notes:
        lines.append(f"Earlier KisanAI guidance: {' | '.join(advice_notes[-3:])}")

    combined = "\n".join(lines).strip()
    if len(combined) > _MAX_SUMMARY_CHARS:
        combined = "…" + combined[-(_MAX_SUMMARY_CHARS - 1):]
    return combined


def _augment_retrieval_query(latest_query: str, recent_turns: List[Tuple[str, str, str]]) -> str:
    """Enrich short follow-up queries with recent farmer context for better E5 retrieval."""
    cleaned = latest_query.strip()
    if not recent_turns or len(cleaned.split()) > _FOLLOW_UP_MAX_WORDS:
        return cleaned
    # Grab last 2 farmer utterances to resolve pronouns / implicit crop references.
    prev_user = [content for role, _lang, content in recent_turns if role == "user"][-2:]
    if not prev_user:
        return cleaned
    context_snip = _trim(" ".join(prev_user), 160)
    return f"{cleaned} (Context: {context_snip})"


def retrieve_safe_evidence_for_chat(
    *,
    retrieval_query: str,
    top_k: int = 3,
) -> Tuple[List[ApprovedEvidenceSnippet], List[AskSource]]:
    """Query existing safe_v2 ChromaDB RAG pipeline; return ONLY approved in-domain chunks."""
    try:
        data = retrieve_evidence(
            RetrievalRequest(query=retrieval_query, class_index=None, top_k=top_k)
        )
    except RetrievalServiceError as exc:
        logger.warning("RAG retrieval skipped for chat turn (%s): %s", exc.status_code, exc.detail)
        return [], []
    except Exception as exc:
        logger.warning("RAG retrieval unavailable for chat turn: %s", type(exc).__name__)
        return [], []

    if data.query_intent_status == "out_of_domain" or data.evidence_status != "sufficient":
        return [], []

    snippets: List[ApprovedEvidenceSnippet] = []
    sources: List[AskSource] = []
    seen_sources: set[str] = set()
    for item in data.results[:top_k]:
        snippets.append(
            ApprovedEvidenceSnippet(
                chunk_id=item.chunk_id,
                source_id=item.source_id,
                source_title=item.source_title or item.source_id,
                section_or_page=item.section_or_page,
                source_url=item.source_url,
                text=_trim(item.text, 550),
            )
        )
        src_key = f"{item.source_title or item.source_id}|{item.section_or_page}"
        if src_key not in seen_sources:
            seen_sources.add(src_key)
            sources.append(
                AskSource(
                    title=f"{item.source_title or item.source_id} ({item.section_or_page})",
                    url=item.source_url,
                    source_type="official_portal",
                )
            )
    return snippets, sources


def build_conversation_context(
    *,
    conversation_id: str,
    owner_id: str,
    latest_query: str,
    cfg: Optional[Settings] = None,
) -> Optional[ConversationContextBundle]:
    """Load recent turns, update rolling summary for long chats, and prepare RAG query."""
    active_cfg = cfg or default_settings
    window = int(active_cfg.CONVERSATION_RECENT_WINDOW or 8)
    loaded = get_conversation_memory_rows(
        conversation_id=conversation_id,
        owner_id=owner_id,
        recent_window=window,
        cfg=active_cfg,
    )
    if loaded is None:
        return None

    existing_summary, up_to_rowid, older_rows, recent_rows = loaded
    active_summary = existing_summary
    if older_rows:
        active_summary = _build_rolling_summary(existing_summary, older_rows)
        newest_old_id = max(int(r["rowid_order"]) for r in older_rows)
        if newest_old_id > up_to_rowid:
            update_memory_summary(
                conversation_id=conversation_id,
                owner_id=owner_id,
                summary_text=active_summary,
                up_to_rowid=newest_old_id,
                cfg=active_cfg,
            )

    recent_turns: List[Tuple[str, str, str]] = [
        (str(r["role"]), str(r["language"]), _trim(str(r["message_content"]), _MAX_TURN_CHARS))
        for r in recent_rows
    ]
    retrieval_query = _augment_retrieval_query(latest_query, recent_turns)
    return ConversationContextBundle(
        memory_summary=active_summary,
        recent_turns=recent_turns,
        retrieval_query=retrieval_query,
    )
