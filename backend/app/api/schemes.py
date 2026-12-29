"""Government Schemes API endpoints for KisanAI."""

from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from ..schemas.common import APIResponse, ErrorResponse
from ..schemas.schemes import SchemeLanguage, SchemesListData, SchemeView
from ..services.schemes_service import (
    SchemesServiceError,
    get_scheme_by_id,
    list_schemes,
)

router = APIRouter(tags=["Government Schemes"])


@router.get(
    "/schemes",
    response_model=APIResponse[SchemesListData],
    summary="List verified Central and Telangana government farmer schemes",
    responses={500: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
)
async def get_schemes(
    language: SchemeLanguage = Query(default="en", description="Display language: en, hi, or te."),
    level: str = Query(default="all", description="Filter by government level: all, central, telangana."),
    category: Optional[str] = Query(default=None, description="Optional category filter."),
    q: Optional[str] = Query(default=None, description="Optional search keyword."),
) -> APIResponse[SchemesListData]:
    """Return official farmer welfare schemes traced to government portals."""
    try:
        data = list_schemes(language=language, level=level, category=category, query=q)
    except SchemesServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    return APIResponse(
        status="success",
        message=f"Returned {data.total_count} official scheme(s).",
        data=data,
    )


@router.get(
    "/schemes/{scheme_id}",
    response_model=APIResponse[SchemeView],
    summary="Get full details of a single government scheme",
    responses={404: {"model": ErrorResponse}, 500: {"model": ErrorResponse}},
)
async def get_scheme_detail(
    scheme_id: str,
    language: SchemeLanguage = Query(default="en", description="Display language: en, hi, or te."),
) -> APIResponse[SchemeView]:
    """Return full details for one official scheme record."""
    try:
        scheme = get_scheme_by_id(scheme_id, language=language)
    except SchemesServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    if scheme is None:
        raise HTTPException(status_code=404, detail=f"Scheme '{scheme_id}' was not found.")

    return APIResponse(
        status="success",
        message="Scheme details loaded.",
        data=scheme,
    )
