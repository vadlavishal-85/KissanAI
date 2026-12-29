"""Pydantic schemas for KisanAI Government Schemes endpoints."""

from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

SchemeLanguage = Literal["en", "hi", "te"]
SchemeLevel = Literal["central", "telangana"]


class SchemeView(BaseModel):
    """Localized farmer-facing scheme record traced to official government sources."""

    model_config = ConfigDict(extra="forbid")

    scheme_id: str
    official_name: str
    government_level: SchemeLevel
    category: str
    short_description: str
    main_benefit: str
    eligibility: List[str] = Field(default_factory=list)
    required_documents: List[str] = Field(default_factory=list)
    application_steps: List[str] = Field(default_factory=list)
    official_url: str
    source_url: str
    source_name: str
    last_verified_date: str
    application_deadline: Optional[str] = None
    current_status: str
    verification_status: str
    language: SchemeLanguage
    translation_note: str


class SchemesListData(BaseModel):
    """Response payload for GET /api/v1/schemes."""

    model_config = ConfigDict(extra="forbid")

    schemes: List[SchemeView]
    total_count: int
    available_categories: List[str]
    disclaimer: str
