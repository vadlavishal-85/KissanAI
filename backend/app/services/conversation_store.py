"""SQLite persistent storage for KisanAI Ask AI conversation history.

Notes:
- Uses Python standard-library `sqlite3` (WAL mode, foreign keys ON, parameterized SQL)
  so zero extra dependencies are required on Python 3.14.
- Kept strictly separate from ChromaDB (`kisanai_tomato_kb_safe_v2`), which stores ONLY
  approved agricultural evidence chunks.
- Enforces strict `owner_id` isolation on every read, append, and delete query.
- Never stores API keys or credentials.
"""

import json
import re
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from ..core.config import Settings, settings as default_settings
from ..schemas.ask_ai import AskAIResponseData, AskLanguage, AskSource
from ..schemas.conversation import (
    ConversationDetailData,
    ConversationMessageView,
    ConversationSummary,
)

_LOCK = threading.Lock()
_INITIALIZED_PATHS: set[str] = set()

_DEFAULT_TITLES: Dict[str, str] = {
    "en": "New Farming Chat",
    "hi": "नई कृषि बातचीत",
    "te": "కొత్త వ్యవసాయ సంభాషణ",
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _db_path(cfg: Optional[Settings] = None) -> Path:
    active = cfg or default_settings
    return Path(active.CONVERSATION_DB_PATH)


def _connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=15.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def ensure_db_initialized(cfg: Optional[Settings] = None) -> Path:
    """Create conversation tables and indexes idempotently."""
    path = _db_path(cfg)
    key = str(path.resolve())
    with _LOCK:
        if key in _INITIALIZED_PATHS and path.is_file():
            return path
        conn = _connect(path)
        try:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS conversations (
                    conversation_id TEXT PRIMARY KEY,
                    owner_id TEXT NOT NULL,
                    owner_type TEXT NOT NULL DEFAULT 'guest',
                    conversation_title TEXT NOT NULL,
                    selected_language TEXT NOT NULL DEFAULT 'en',
                    memory_summary TEXT,
                    summary_up_to_rowid INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    last_message_at TEXT
                );

                CREATE TABLE IF NOT EXISTS messages (
                    rowid_order INTEGER PRIMARY KEY AUTOINCREMENT,
                    message_id TEXT NOT NULL UNIQUE,
                    conversation_id TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
                    message_content TEXT NOT NULL,
                    language TEXT NOT NULL DEFAULT 'en',
                    created_at TEXT NOT NULL,
                    response_status TEXT,
                    source_references TEXT,
                    structured_payload TEXT,
                    FOREIGN KEY (conversation_id)
                        REFERENCES conversations(conversation_id)
                        ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_conversations_owner_activity
                    ON conversations (owner_id, COALESCE(last_message_at, updated_at) DESC);

                CREATE INDEX IF NOT EXISTS idx_messages_conv_order
                    ON messages (conversation_id, rowid_order ASC);
                """
            )
            conn.commit()
            _INITIALIZED_PATHS.add(key)
        finally:
            conn.close()
    return path


def generate_conversation_title(first_question: str, language: AskLanguage = "en") -> str:
    """Generate a concise human-readable title from the first farmer question."""
    cleaned = re.sub(r"\s+", " ", (first_question or "").strip())
    if not cleaned:
        return _DEFAULT_TITLES.get(language, "New Farming Chat")
    cleaned = re.sub(r"[?!।.]+$", "", cleaned).strip()
    if len(cleaned) <= 52:
        return cleaned
    short = cleaned[:52]
    last_space = short.rfind(" ")
    if last_space > 24:
        short = short[:last_space]
    return f"{short.strip()}…"


def _row_to_summary(row: sqlite3.Row) -> ConversationSummary:
    return ConversationSummary(
        conversation_id=row["conversation_id"],
        owner_type=row["owner_type"] if row["owner_type"] in ("guest", "farmer") else "guest",
        conversation_title=row["conversation_title"],
        selected_language=row["selected_language"] if row["selected_language"] in ("en", "hi", "te") else "en",
        message_count=int(row["message_count"] or 0),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        last_message_at=row["last_message_at"],
    )


def _row_to_message(row: sqlite3.Row) -> ConversationMessageView:
    sources: List[AskSource] = []
    if row["source_references"]:
        try:
            raw_sources = json.loads(row["source_references"])
            if isinstance(raw_sources, list):
                sources = [AskSource.model_validate(s) for s in raw_sources]
        except Exception:
            sources = []

    structured: Optional[AskAIResponseData] = None
    if row["structured_payload"]:
        try:
            structured = AskAIResponseData.model_validate(json.loads(row["structured_payload"]))
        except Exception:
            structured = None

    return ConversationMessageView(
        message_id=row["message_id"],
        conversation_id=row["conversation_id"],
        role=row["role"],
        message_content=row["message_content"],
        language=row["language"] if row["language"] in ("en", "hi", "te") else "en",
        created_at=row["created_at"],
        response_status=row["response_status"],
        source_references=sources,
        structured_response=structured,
    )


def create_conversation(
    *,
    owner_id: str,
    owner_type: str = "guest",
    title: Optional[str] = None,
    language: AskLanguage = "en",
    cfg: Optional[Settings] = None,
) -> ConversationSummary:
    path = ensure_db_initialized(cfg)
    cid = f"conv_{uuid.uuid4().hex}"
    now = _utc_now()
    final_title = (title or "").strip()[:120] or _DEFAULT_TITLES.get(language, "New Farming Chat")
    with _LOCK:
        conn = _connect(path)
        try:
            conn.execute(
                """
                INSERT INTO conversations
                    (conversation_id, owner_id, owner_type, conversation_title, selected_language,
                     memory_summary, summary_up_to_rowid, created_at, updated_at, last_message_at)
                VALUES (?, ?, ?, ?, ?, NULL, 0, ?, ?, NULL)
                """,
                (cid, owner_id, owner_type, final_title, language, now, now),
            )
            conn.commit()
        finally:
            conn.close()
    return ConversationSummary(
        conversation_id=cid,
        owner_type="farmer" if owner_type == "farmer" else "guest",
        conversation_title=final_title,
        selected_language=language,
        message_count=0,
        created_at=now,
        updated_at=now,
        last_message_at=None,
    )


def list_conversations(
    *,
    owner_id: str,
    search: Optional[str] = None,
    limit: int = 50,
    cfg: Optional[Settings] = None,
) -> List[ConversationSummary]:
    path = ensure_db_initialized(cfg)
    q = (search or "").strip()
    bounded_limit = max(1, min(100, int(limit)))
    with _LOCK:
        conn = _connect(path)
        try:
            if q:
                like = f"%{q}%"
                rows = conn.execute(
                    """
                    SELECT c.*,
                           (SELECT COUNT(*) FROM messages m WHERE m.conversation_id = c.conversation_id) AS message_count
                    FROM conversations c
                    WHERE c.owner_id = ?
                      AND (
                          c.conversation_title LIKE ?
                          OR EXISTS (
                              SELECT 1 FROM messages m2
                              WHERE m2.conversation_id = c.conversation_id
                                AND m2.message_content LIKE ?
                          )
                      )
                    ORDER BY COALESCE(c.last_message_at, c.updated_at) DESC
                    LIMIT ?
                    """,
                    (owner_id, like, like, bounded_limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT c.*,
                           (SELECT COUNT(*) FROM messages m WHERE m.conversation_id = c.conversation_id) AS message_count
                    FROM conversations c
                    WHERE c.owner_id = ?
                    ORDER BY COALESCE(c.last_message_at, c.updated_at) DESC
                    LIMIT ?
                    """,
                    (owner_id, bounded_limit),
                ).fetchall()
            return [_row_to_summary(r) for r in rows]
        finally:
            conn.close()


def get_conversation_detail(
    *,
    conversation_id: str,
    owner_id: str,
    cfg: Optional[Settings] = None,
) -> Optional[ConversationDetailData]:
    path = ensure_db_initialized(cfg)
    with _LOCK:
        conn = _connect(path)
        try:
            c_row = conn.execute(
                """
                SELECT c.*,
                       (SELECT COUNT(*) FROM messages m WHERE m.conversation_id = c.conversation_id) AS message_count
                FROM conversations c
                WHERE c.conversation_id = ? AND c.owner_id = ?
                """,
                (conversation_id, owner_id),
            ).fetchone()
            if c_row is None:
                return None
            m_rows = conn.execute(
                """
                SELECT * FROM messages
                WHERE conversation_id = ?
                ORDER BY rowid_order ASC
                """,
                (conversation_id,),
            ).fetchall()
            return ConversationDetailData(
                conversation=_row_to_summary(c_row),
                messages=[_row_to_message(r) for r in m_rows],
                has_memory_summary=bool(c_row["memory_summary"]),
            )
        finally:
            conn.close()


def get_conversation_memory_rows(
    *,
    conversation_id: str,
    owner_id: str,
    recent_window: int = 8,
    cfg: Optional[Settings] = None,
) -> Optional[Tuple[Optional[str], int, List[sqlite3.Row], List[sqlite3.Row]]]:
    """Return (existing_summary, summary_up_to_rowid, older_rows_to_summarize, recent_rows)."""
    path = ensure_db_initialized(cfg)
    with _LOCK:
        conn = _connect(path)
        try:
            c_row = conn.execute(
                "SELECT memory_summary, summary_up_to_rowid FROM conversations WHERE conversation_id = ? AND owner_id = ?",
                (conversation_id, owner_id),
            ).fetchone()
            if c_row is None:
                return None
            all_rows = conn.execute(
                """
                SELECT rowid_order, role, message_content, language, response_status
                FROM messages
                WHERE conversation_id = ?
                ORDER BY rowid_order ASC
                """,
                (conversation_id,),
            ).fetchall()
            existing_summary = c_row["memory_summary"]
            up_to = int(c_row["summary_up_to_rowid"] or 0)
            if len(all_rows) <= recent_window:
                return existing_summary, up_to, [], all_rows
            cutoff = len(all_rows) - recent_window
            older = [r for r in all_rows[:cutoff] if int(r["rowid_order"]) > up_to]
            recent = all_rows[cutoff:]
            return existing_summary, up_to, older, recent
        finally:
            conn.close()


def update_memory_summary(
    *,
    conversation_id: str,
    owner_id: str,
    summary_text: str,
    up_to_rowid: int,
    cfg: Optional[Settings] = None,
) -> None:
    path = ensure_db_initialized(cfg)
    with _LOCK:
        conn = _connect(path)
        try:
            conn.execute(
                """
                UPDATE conversations
                SET memory_summary = ?, summary_up_to_rowid = ?, updated_at = ?
                WHERE conversation_id = ? AND owner_id = ?
                """,
                (summary_text[:1800], up_to_rowid, _utc_now(), conversation_id, owner_id),
            )
            conn.commit()
        finally:
            conn.close()


def save_exchange(
    *,
    conversation_id: str,
    owner_id: str,
    user_query: str,
    language: AskLanguage,
    response: AskAIResponseData,
    cfg: Optional[Settings] = None,
) -> Optional[Tuple[ConversationSummary, ConversationMessageView, ConversationMessageView]]:
    """Atomically save farmer question and KisanAI reply, updating title and timestamps."""
    path = ensure_db_initialized(cfg)
    user_mid = f"msg_{uuid.uuid4().hex}"
    asst_mid = f"msg_{uuid.uuid4().hex}"
    t_user = _utc_now()
    t_asst = _utc_now()

    if response.status == "answered":
        parts = [response.direct_answer or ""]
        for pt in response.key_points:
            parts.append(f"• {pt}")
        if response.practical_recommendation:
            parts.append(response.practical_recommendation)
        asst_content = "\n".join(p for p in parts if p.strip()).strip()
    else:
        asst_content = response.message

    sources_json = json.dumps([s.model_dump() for s in response.sources], ensure_ascii=False)
    payload_json = response.model_dump_json()

    with _LOCK:
        conn = _connect(path)
        try:
            c_row = conn.execute(
                """
                SELECT c.*,
                       (SELECT COUNT(*) FROM messages m WHERE m.conversation_id = c.conversation_id) AS message_count
                FROM conversations c
                WHERE c.conversation_id = ? AND c.owner_id = ?
                """,
                (conversation_id, owner_id),
            ).fetchone()
            if c_row is None:
                return None

            is_first = int(c_row["message_count"] or 0) == 0
            new_title = (
                generate_conversation_title(user_query, language)
                if is_first
                else c_row["conversation_title"]
            )

            conn.execute(
                """
                INSERT INTO messages
                    (message_id, conversation_id, role, message_content, language, created_at,
                     response_status, source_references, structured_payload)
                VALUES (?, ?, 'user', ?, ?, ?, NULL, NULL, NULL)
                """,
                (user_mid, conversation_id, user_query, language, t_user),
            )
            conn.execute(
                """
                INSERT INTO messages
                    (message_id, conversation_id, role, message_content, language, created_at,
                     response_status, source_references, structured_payload)
                VALUES (?, ?, 'assistant', ?, ?, ?, ?, ?, ?)
                """,
                (
                    asst_mid,
                    conversation_id,
                    asst_content,
                    language,
                    t_asst,
                    response.status,
                    sources_json,
                    payload_json,
                ),
            )
            conn.execute(
                """
                UPDATE conversations
                SET conversation_title = ?, selected_language = ?, updated_at = ?, last_message_at = ?
                WHERE conversation_id = ? AND owner_id = ?
                """,
                (new_title, language, t_asst, t_asst, conversation_id, owner_id),
            )
            conn.commit()

            updated_row = conn.execute(
                """
                SELECT c.*,
                       (SELECT COUNT(*) FROM messages m WHERE m.conversation_id = c.conversation_id) AS message_count
                FROM conversations c
                WHERE c.conversation_id = ? AND c.owner_id = ?
                """,
                (conversation_id, owner_id),
            ).fetchone()
            summary = _row_to_summary(updated_row)
        finally:
            conn.close()

    user_msg = ConversationMessageView(
        message_id=user_mid,
        conversation_id=conversation_id,
        role="user",
        message_content=user_query,
        language=language,
        created_at=t_user,
    )
    asst_msg = ConversationMessageView(
        message_id=asst_mid,
        conversation_id=conversation_id,
        role="assistant",
        message_content=asst_content,
        language=language,
        created_at=t_asst,
        response_status=response.status,
        source_references=response.sources,
        structured_response=response,
    )
    return summary, user_msg, asst_msg


def delete_conversation(
    *,
    conversation_id: str,
    owner_id: str,
    cfg: Optional[Settings] = None,
) -> bool:
    path = ensure_db_initialized(cfg)
    with _LOCK:
        conn = _connect(path)
        try:
            cur = conn.execute(
                "DELETE FROM conversations WHERE conversation_id = ? AND owner_id = ?",
                (conversation_id, owner_id),
            )
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()


def clear_owner_conversations(
    *,
    owner_id: str,
    cfg: Optional[Settings] = None,
) -> int:
    path = ensure_db_initialized(cfg)
    with _LOCK:
        conn = _connect(path)
        try:
            cur = conn.execute(
                "DELETE FROM conversations WHERE owner_id = ?",
                (owner_id,),
            )
            conn.commit()
            return int(cur.rowcount or 0)
        finally:
            conn.close()
