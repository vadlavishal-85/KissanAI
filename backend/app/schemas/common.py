"""Common reusable Pydantic schemas shared across KisanAI endpoints."""

from typing import Generic, Optional, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class HealthResponse(BaseModel):
    """Response schema for the service health-check endpoint."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "status": "healthy",
                "application": "KisanAI",
                "version": "1.0.0",
            }
        }
    )

    status: str = Field(..., description="Current operational status of the backend.")
    application: str = Field(..., description="Application name.")
    version: str = Field(..., description="Current API version.")


class ErrorResponse(BaseModel):
    """Standardized error response schema for API exceptions."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "status": "error",
                "error": "Not Found",
                "detail": "The requested resource was not found.",
                "status_code": 404,
            }
        }
    )

    status: str = Field(default="error", description="Response status indicator.")
    error: str = Field(..., description="Short error category or label.")
    detail: Optional[str] = Field(
        default=None, description="Human-readable error description."
    )
    status_code: int = Field(..., description="HTTP status code.")


class APIResponse(BaseModel, Generic[T]):
    """Generic response envelope reusable for future advisory and vision endpoints."""

    status: str = Field(default="success", description="Response status indicator.")
    message: str = Field(..., description="Human-readable response message.")
    data: Optional[T] = Field(
        default=None, description="Optional structured payload."
    )
