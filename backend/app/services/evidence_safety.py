"""Deterministic agricultural content-safety validator for KisanAI evidence chunks.

IMPORTANT SCOPE NOTICE:
This module is a conservative **content-safety filter**, NOT a legal regulatory
verification service. Passing this filter does NOT certify current CIB&RC legal
registration, crop label claims, or local agronomic suitability. Any chunk that
contains prohibited/restricted chemical mentions, antibiotics, chemical dosages,
spray instructions, or off-crop treatment contamination is quarantined rather
than silently approved.
"""

import re
from dataclasses import dataclass, field
from typing import Dict, List, Literal, Pattern, Sequence, Tuple

SafetyStatus = Literal[
    "approved_diagnostic",
    "approved_cultural_ipm",
    "quarantined_chemical",
    "quarantined_off_crop",
    "quarantined_mixed_or_uncertain",
]

# Prohibited, restricted, or heavily regulated active ingredients / products
# identified in the Phase 4 Step 1 audit (case-insensitive + minor typos/spacing).
PROHIBITED_OR_RESTRICTED_PATTERNS: Tuple[Tuple[str, Pattern[str]], ...] = (
    ("captafol", re.compile(r"\bcaptafol\b", re.IGNORECASE)),
    ("phorate", re.compile(r"\bphorate\b", re.IGNORECASE)),
    ("dimethoate", re.compile(r"\bdimethoate\b", re.IGNORECASE)),
    ("carbofuran", re.compile(r"\bcarbofuran\b", re.IGNORECASE)),
    ("agrimycin", re.compile(r"\bagri[- ]?mycin(?:[- ]?100)?\b", re.IGNORECASE)),
    ("streptomycin", re.compile(r"\bstreptomyc(?:in|ine)\b", re.IGNORECASE)),
    ("streptocycline", re.compile(r"\bstreptocyclin(?:e)?\b", re.IGNORECASE)),
    ("tetracycline", re.compile(r"\b(?:oxy)?tetracyclin(?:e)?\b", re.IGNORECASE)),
    ("antibiotic", re.compile(r"\bantibiotic(?:s)?\b", re.IGNORECASE)),
    ("carbendazim", re.compile(r"\bcarbendazim\b", re.IGNORECASE)),
    ("oxydemeton-methyl", re.compile(r"\boxydemeton[- ]?methyl\b", re.IGNORECASE)),
    ("acephate", re.compile(r"\bacephate\b", re.IGNORECASE)),
)

# Additional pesticide active ingredients and chemical classes (historical/unverified
# in current 2014 / undated PDFs; never surface raw recommendations to farmers).
CHEMICAL_INGREDIENT_PATTERNS: Tuple[Tuple[str, Pattern[str]], ...] = (
    ("captan", re.compile(r"\bcaptan\b", re.IGNORECASE)),
    ("mancozeb", re.compile(r"\bmancozeb\b", re.IGNORECASE)),
    ("azoxystrobin", re.compile(r"\bazoxystrobin\b", re.IGNORECASE)),
    ("pyraclostrobin", re.compile(r"\bpyraclostrobin\b", re.IGNORECASE)),
    ("metalaxyl", re.compile(r"\bmetalaxyl\b", re.IGNORECASE)),
    ("iprodione", re.compile(r"\biprodione\b", re.IGNORECASE)),
    ("kitazin", re.compile(r"\bkitazin\b", re.IGNORECASE)),
    ("zineb", re.compile(r"\bzineb\b", re.IGNORECASE)),
    ("propineb", re.compile(r"\bpropineb\b", re.IGNORECASE)),
    ("metiram", re.compile(r"\bmet(?:iram|riam)\b", re.IGNORECASE)),
    ("tebuconazole", re.compile(r"\btebuconazole\b", re.IGNORECASE)),
    ("famoxadone", re.compile(r"\bfamoxadone\b", re.IGNORECASE)),
    ("cymoxanil", re.compile(r"\bcymoxanil\b", re.IGNORECASE)),
    ("cyazofamid", re.compile(r"\bcyaz[ao]famid\b", re.IGNORECASE)),
    ("copper_oxychloride", re.compile(r"\bcopper\s+oxy\s*chloride\b", re.IGNORECASE)),
    ("bordeaux_mixture", re.compile(r"\bbordeaux\s+mixture\b", re.IGNORECASE)),
    ("imidacloprid", re.compile(r"\bimidacloprid\b", re.IGNORECASE)),
    ("thiamethoxam", re.compile(r"\bthiamethoxam\b", re.IGNORECASE)),
    ("malathion", re.compile(r"\bmalathion\b", re.IGNORECASE)),
    ("cyantraniliprole", re.compile(r"\bcyantraniliprole\b", re.IGNORECASE)),
    ("spiromesifen", re.compile(r"\bspiromesifen\b", re.IGNORECASE)),
    ("fenazaquin", re.compile(r"\bfenazaquin\b", re.IGNORECASE)),
    ("dazomet", re.compile(r"\bdazomet\b", re.IGNORECASE)),
    ("kerosene", re.compile(r"\bkerosene\b", re.IGNORECASE)),
    ("chemical_control_heading", re.compile(r"\bchemical\s+control\b", re.IGNORECASE)),
    ("chemical_class_term", re.compile(r"\b(?:fungicide|insecticide|bactericide|acaricide|miticide|pesticide)(?:s)?\b", re.IGNORECASE)),
)

# Formulation suffixes, concentration rates, and chemical application instructions.
DOSAGE_AND_SPRAY_PATTERNS: Tuple[Tuple[str, Pattern[str]], ...] = (
    (
        "pesticide_formulation_code",
        re.compile(r"\b\d+(?:\.\d+)?\s*%\s*(?:wp|ec|sc|sl|wg|od|cg|ws|sp|dp|ds|w/w)\b", re.IGNORECASE),
    ),
    (
        "chemical_rate_per_volume_or_area",
        re.compile(
            r"(?:@\s*)?\d+(?:\.\d+)?(?:\s*-\s*\d+(?:\.\d+)?)?\s*"
            r"(?:g|gm|kg|ml|l|lit|litre|liter)s?\s*/\s*"
            r"(?:l|lit|litre|liter|ha|hectare|acre|kg(?:\s+of)?\s+seed)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "chemical_in_water_volume",
        re.compile(r"\bin\s+\d+(?:-\d+)?\s*(?:l|lit|litre|liter)s?\s+(?:of\s+)?water\b", re.IGNORECASE),
    ),
    (
        "spray_interval_instruction",
        re.compile(r"\b(?:twice|thrice|\d+\s+times)\s+at\s+\d+(?:-\d+)?\s+days?\s+intervals?\b", re.IGNORECASE),
    ),
    (
        "ppm_concentration",
        re.compile(r"\b\d+(?:\.\d+)?\s*ppm\b", re.IGNORECASE),
    ),
    (
        "spray_or_drench_instruction",
        re.compile(r"\b(?:s\[paryinmg|spray(?:ing)?|soil\s+drench|spot\s+drench|dip\s+the\s+roots)\b", re.IGNORECASE),
    ),
)

# Off-crop disease/treatment contamination signals (avoids flagging benign host-range lists).
OFF_CROP_PATTERNS: Tuple[Tuple[str, Pattern[str]], ...] = (
    ("onion_purple_blotch", re.compile(r"\bpurple\s+blotch\s+of\s+onion\b|\bonion\s+leaf\s+blight\b", re.IGNORECASE)),
    ("chilli_crop_heading", re.compile(r"\(\s*i+\s*\)\s*chillies\s*:|for\s+every\s+\d+\s+rows\s+of\s+chilli", re.IGNORECASE)),
    ("multi_crop_leaf_spot_table", re.compile(r"\(\s*vi?\.?\s*\)\s*onion|\(\s*viii\s*\)\s*water\s*melon|\(\s*iii\s*\)\s*bhendi", re.IGNORECASE)),
)

# Simple lexical cues to classify clean approved chunks as diagnostic vs cultural IPM.
_CULTURAL_IPM_CUES = re.compile(
    r"\b(?:sticky\s+traps?|light\s+traps?|pan\s+water|nematode\s+extraction|ecological\s+engineering|"
    r"crop\s+rotation|raised\s+beds?|solarization|barrier\s+crop|yellow\s+sticky)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class SafetyAssessment:
    """Result of running deterministic content-safety checks on a single text chunk."""

    status: SafetyStatus
    is_safe: bool
    risk_indicators: List[str] = field(default_factory=list)
    reasons: List[str] = field(default_factory=list)
    future_safe_summary_possible: bool = False


def assess_text_safety(text: str) -> SafetyAssessment:
    """Conservatively assess whether an agricultural text chunk is safe for farmer-facing RAG."""
    cleaned = (text or "").strip()
    if not cleaned:
        return SafetyAssessment(
            status="quarantined_mixed_or_uncertain",
            is_safe=False,
            risk_indicators=["empty_text"],
            reasons=["Chunk text is empty or whitespace only."],
            future_safe_summary_possible=False,
        )

    prohibited_hits = [label for label, pat in PROHIBITED_OR_RESTRICTED_PATTERNS if pat.search(cleaned)]
    chemical_hits = [label for label, pat in CHEMICAL_INGREDIENT_PATTERNS if pat.search(cleaned)]
    dosage_hits = [label for label, pat in DOSAGE_AND_SPRAY_PATTERNS if pat.search(cleaned)]
    off_crop_hits = [label for label, pat in OFF_CROP_PATTERNS if pat.search(cleaned)]

    all_chem = prohibited_hits + chemical_hits + dosage_hits
    has_chem = bool(all_chem)
    has_off_crop = bool(off_crop_hits)

    reasons: List[str] = []
    if prohibited_hits:
        reasons.append(
            f"Contains prohibited/restricted/antibiotic chemical reference(s): {', '.join(prohibited_hits)}."
        )
    if chemical_hits:
        reasons.append(
            f"Contains unverified historical chemical ingredient or class reference(s): {', '.join(chemical_hits)}."
        )
    if dosage_hits:
        reasons.append(
            f"Contains dosage, formulation, concentration, or spray-instruction pattern(s): {', '.join(dosage_hits)}."
        )
    if off_crop_hits:
        reasons.append(
            f"Contains off-crop disease or multi-crop treatment contamination: {', '.join(off_crop_hits)}."
        )

    if has_chem and has_off_crop:
        return SafetyAssessment(
            status="quarantined_mixed_or_uncertain",
            is_safe=False,
            risk_indicators=sorted(set(all_chem + off_crop_hits)),
            reasons=reasons,
            future_safe_summary_possible=True,
        )
    if has_off_crop:
        return SafetyAssessment(
            status="quarantined_off_crop",
            is_safe=False,
            risk_indicators=sorted(set(off_crop_hits)),
            reasons=reasons,
            future_safe_summary_possible=True,
        )
    if has_chem:
        return SafetyAssessment(
            status="quarantined_chemical",
            is_safe=False,
            risk_indicators=sorted(set(all_chem)),
            reasons=reasons,
            future_safe_summary_possible=True,
        )

    # Clean chunk: distinguish cultural/IPM monitoring instructions from diagnostic biology.
    if _CULTURAL_IPM_CUES.search(cleaned):
        return SafetyAssessment(
            status="approved_cultural_ipm",
            is_safe=True,
            risk_indicators=[],
            reasons=["No prohibited/restricted chemicals, pesticide dosages, or off-crop treatment contamination detected; contains cultural/IPM monitoring content."],
            future_safe_summary_possible=False,
        )
    return SafetyAssessment(
        status="approved_diagnostic",
        is_safe=True,
        risk_indicators=[],
        reasons=["No prohibited/restricted chemicals, pesticide dosages, or off-crop treatment contamination detected; contains diagnostic symptoms/biology/epidemiology content."],
        future_safe_summary_possible=False,
    )


def summarize_assessments(assessments: Dict[str, SafetyAssessment]) -> Dict[str, int]:
    """Return status counts across a dict of chunk_id -> SafetyAssessment."""
    counts: Dict[str, int] = {
        "approved_diagnostic": 0,
        "approved_cultural_ipm": 0,
        "quarantined_chemical": 0,
        "quarantined_off_crop": 0,
        "quarantined_mixed_or_uncertain": 0,
    }
    for item in assessments.values():
        counts[item.status] = counts.get(item.status, 0) + 1
    counts["total"] = len(assessments)
    counts["approved_total"] = counts["approved_diagnostic"] + counts["approved_cultural_ipm"]
    counts["quarantined_total"] = counts["total"] - counts["approved_total"]
    return counts
