"""Pydantic schemas for persistent Ask AI conversation history & memory."""

from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .ask_ai import AskAIResponseData, AskLanguage, AskSource

MessageRole = Literal["user", "assistant"]


class CreateConversationRequest(BaseModel):
    """Request body for POST /api/v1/conversations."""

    model_config = ConfigDict(extra="forbid")

    title: Optional[str] = Field(default=None, max_length=120)
    language: AskLanguage = Field(default="en")


class SendMessageRequest(BaseModel):
    """Request body for POST /api/v1/conversations/{conversation_id}/messages."""

    model_config = ConfigDict(extra="forbid")

    query: str = Field(..., min_length=1, max_length=1000)
    language: AskLanguage = Field(default="en")

    @field_validator("query")
    @classmethod
    def reject_blank_query(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("query must not be blank")
        return cleaned


class ConversationSummary(BaseModel):
    """Sidebar metadata summary for one saved conversation."""

    model_config = ConfigDict(extra="forbid")

    conversation_id: str
    owner_type: Literal["guest", "farmer"] = "guest"
    conversation_title: str
    selected_language: AskLanguage
    message_count: int = 0
    created_at: str
    updated_at: str
    last_message_at: Optional[str] = None


class ConversationMessageView(BaseModel):
    """Saved message returned from conversation history."""

    model_config = ConfigDict(extra="forbid")

    message_id: str
    conversation_id: str
    role: MessageRole
    message_content: str
    language: AskLanguage
    created_at: str
    response_status: Optional[str] = None
    source_references: List[AskSource] = Field(default_factory=list)
    structured_response: Optional[AskAIResponseData] = None


class ConversationDetailData(BaseModel):
    """Full conversation metadata plus ordered message list."""

    model_config = ConfigDict(extra="forbid")

    conversation: ConversationSummary
    messages: List[ConversationMessageView] = Field(default_factory=list)
    has_memory_summary: bool = False


class SendMessageResponseData(BaseModel):
    """Response payload after persisting both farmer message and KisanAI reply."""

    model_config = ConfigDict(extra="forbid")

    conversation: ConversationSummary
    user_message: ConversationMessageView
    assistant_message: ConversationMessageView
    response: AskAIResponseData


class DeleteConversationResult(BaseModel):
    """Result returned when deleting one or all conversations."""

    model_config = ConfigDict(extra="forbid")

    deleted_count: int
    message: str
