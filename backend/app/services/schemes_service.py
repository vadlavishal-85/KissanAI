"""Service for loading, filtering, and localizing official government schemes."""

import json
import logging
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..core.config import PROJECT_ROOT
from ..schemas.schemes import SchemeLanguage, SchemesListData, SchemeView

logger = logging.getLogger(__name__)

DEFAULT_SCHEMES_FILE = PROJECT_ROOT / "data" / "schemes" / "official_schemes.json"

SCHEMES_DISCLAIMER = (
    "Scheme eligibility, benefit amounts, documents, and enrollment windows can change "
    "periodically by government notification. Always verify current details on the linked "
    "official .gov.in portal or with your local agriculture office (AEO / Rythu Vedika)."
)

TRANSLATION_NOTES: Dict[SchemeLanguage, str] = {
    "en": "Official English name and summary derived from the cited government portal. Verify current rules officially.",
    "hi": (
        "आधिकारिक योजना नाम अंग्रेज़ी में रखा गया है। हिंदी सारांश किसानों की सुविधा के लिए तैयार किया गया है; "
        "कानूनी या अंतिम जानकारी के लिए आधिकारिक सरकारी पोर्टल देखें।"
    ),
    "te": (
        "అధికారిక పథకం పేరు ఆంగ్లంలో ఉంచబడింది. తెలుగు సారాంశం రైతుల సౌకర్యం కోసం అందించబడింది; "
        "చివరి మరియు అధికారిక వివరాల కోసం ప్రభుత్వ పోర్టల్‌ను సరిచూడండి."
    ),
}


class SchemesServiceError(Exception):
    """Raised when the schemes catalog cannot be read or validated."""

    def __init__(self, detail: str, status_code: int = 500) -> None:
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


@lru_cache(maxsize=4)
def _load_raw_schemes(schemes_path_str: str) -> List[Dict[str, Any]]:
    path = Path(schemes_path_str)
    if not path.is_file():
        raise SchemesServiceError(
            "Official government schemes catalog file is not available on this server.",
            status_code=503,
        )
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        logger.error("Failed to read schemes catalog: %s", exc)
        raise SchemesServiceError(
            "Failed to load government schemes catalog.",
            status_code=500,
        ) from exc

    if not isinstance(payload, list):
        raise SchemesServiceError("Schemes catalog format is invalid.", status_code=500)
    return payload


def _pick_text(field: Any, language: SchemeLanguage) -> str:
    if isinstance(field, dict):
        return str(field.get(language) or field.get("en") or "")
    return str(field or "")


def _pick_list(field: Any, language: SchemeLanguage) -> List[str]:
    if isinstance(field, dict):
        items = field.get(language) or field.get("en") or []
    elif isinstance(field, list):
        items = field
    else:
        items = []
    return [str(item) for item in items]


def _to_scheme_view(raw: Dict[str, Any], language: SchemeLanguage) -> SchemeView:
    level = str(raw.get("government_level", "central")).lower()
    if level not in ("central", "telangana"):
        level = "central"

    return SchemeView(
        scheme_id=str(raw["scheme_id"]),
        official_name=str(raw["official_name"]),
        government_level=level,  # type: ignore[arg-type]
        category=str(raw.get("category", "General")),
        short_description=_pick_text(raw.get("short_description"), language),
        main_benefit=_pick_text(raw.get("main_benefit"), language),
        eligibility=_pick_list(raw.get("eligibility"), language),
        required_documents=_pick_list(raw.get("required_documents"), language),
        application_steps=_pick_list(raw.get("application_steps"), language),
        official_url=str(raw["official_url"]),
        source_url=str(raw.get("source_url") or raw["official_url"]),
        source_name=str(raw.get("source_name", "Official Government Portal")),
        last_verified_date=str(raw.get("last_verified_date", "")),
        application_deadline=raw.get("application_deadline"),
        current_status=str(
            raw.get("current_status", "Verify current status on the official portal.")
        ),
        verification_status=str(raw.get("verification_status", "verified_official_portal")),
        language=language,
        translation_note=TRANSLATION_NOTES[language],
    )


def list_schemes(
    *,
    language: SchemeLanguage = "en",
    level: str = "all",
    category: Optional[str] = None,
    query: Optional[str] = None,
    schemes_path: Path = DEFAULT_SCHEMES_FILE,
) -> SchemesListData:
    """Return filtered and localized official government schemes."""
    raw_items = _load_raw_schemes(str(schemes_path.resolve()))
    categories = sorted({str(item.get("category", "General")) for item in raw_items})

    norm_level = (level or "all").strip().lower()
    norm_category = (category or "").strip().lower()
    norm_query = (query or "").strip().lower()

    results: List[SchemeView] = []
    for raw in raw_items:
        item_level = str(raw.get("government_level", "")).strip().lower()
        if norm_level not in ("all", "") and item_level != norm_level:
            continue

        item_category = str(raw.get("category", "")).strip().lower()
        if norm_category and norm_category != "all" and item_category != norm_category:
            continue

        view = _to_scheme_view(raw, language)

        if norm_query:
            # Match against both localized text and English official fields for multilingual search.
            haystack_parts = [
                view.official_name,
                view.category,
                view.government_level,
                view.short_description,
                view.main_benefit,
                _pick_text(raw.get("short_description"), "en"),
                _pick_text(raw.get("main_benefit"), "en"),
                " ".join(view.eligibility),
                " ".join(view.required_documents),
                view.source_name,
            ]
            haystack = " ".join(haystack_parts).lower()
            if norm_query not in haystack:
                continue

        results.append(view)

    return SchemesListData(
        schemes=results,
        total_count=len(results),
        available_categories=categories,
        disclaimer=SCHEMES_DISCLAIMER,
    )


def get_scheme_by_id(
    scheme_id: str,
    *,
    language: SchemeLanguage = "en",
    schemes_path: Path = DEFAULT_SCHEMES_FILE,
) -> Optional[SchemeView]:
    """Return a single localized scheme by its identifier, or None if not found."""
    raw_items = _load_raw_schemes(str(schemes_path.resolve()))
    target = scheme_id.strip().lower()
    for raw in raw_items:
        if str(raw.get("scheme_id", "")).strip().lower() == target:
            return _to_scheme_view(raw, language)
    return None
