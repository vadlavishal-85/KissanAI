"""Layered multilingual query-intent / OOD detection for KisanAI (Phase 4.5, Step 5).

Uses the EXISTING local `intfloat/multilingual-e5-small` embeddings — zero new model
downloads, zero extra VRAM, and <1 ms dot-product overhead per query after embedding.

How it works:
Instead of comparing a query to tomato chunks using a single cosine threshold (which
suffers from E5's compressed positive cone around 0.72-0.81 similarity), this gate
computes a contrastive domain margin in symmetric `query:` -> `query:` space:

    intent_score = mean(top_k_pos_sims) - mean(top_k_neg_sims)

Subtracting non-agricultural domain anchors cancels the anisotropic cosine offset
across English, Hindi, and Telugu simultaneously. Thresholds are calibrated strictly
on the 78-query calibration split, leaving an explicit `ambiguous` abstention band.

IMPORTANT:
- `intent_score` is a contrastive cosine margin, NOT a probability.
- Does NOT use disease-class prediction or hard-coded keyword blocklists.
- Does NOT guarantee 100% open-domain OOD rejection on unseen farmer/adversarial queries.
"""

import logging
import math
import threading
from dataclasses import dataclass
from typing import Dict, List, Literal, Optional, Sequence, Tuple

from ..core.config import settings
from .embedding_service import EmbeddingService

logger = logging.getLogger(__name__)

QueryIntentStatus = Literal["in_domain", "out_of_domain", "ambiguous", "not_evaluated"]

# Generic multilingual domain anchors — authored at the domain level (NO benchmark
# queries copied). Kept compact so startup embedding takes ~110 ms on CUDA.
POSITIVE_DOMAIN_ANCHORS: Tuple[str, ...] = (
    # English
    "Tomato leaf disease symptoms such as spots, blight, curling, yellowing, mosaic, mold, or wilting",
    "Agricultural pest and mite infestation damage on tomato plants and crop foliage",
    "Integrated pest management, nursery care, sanitation, and cultivation practices for tomato crops",
    "Plant pathology diagnosis of fungal, bacterial, and viral infections on vegetable leaves",
    # Hindi
    "टमाटर की पत्तियों के रोग लक्षण जैसे धब्बे, झुलसा, पत्ती मुड़ना, पीलापन और मोज़ेक",
    "टमाटर की फसल पर कीट, मकड़ी और सफेद मक्खी का प्रकोप एवं खेती की देखभाल",
    "सब्जी और टमाटर की खेती में रोग नियंत्रण, खेत की स्वच्छता और फसल प्रबंधन",
    # Telugu
    "టమాటా ఆకులపై మచ్చలు, బ్లైట్, ఆకు ముడత, పసుపు రంగు మరియు మొజాయిక్ వ్యాధి లక్షణాలు",
    "టమాటా పంటపై పురుగులు, నల్లి మరియు తెల్లదోమ నష్టం మరియు వ్యవసాయ నిర్వహణ",
    "కూరగాయల మరియు టమాటా సాగులో వ్యాధి నివారణ, నారుమడి సంరక్షణ మరియు పంట ఆరోగ్యం",
)

NEGATIVE_DOMAIN_ANCHORS: Tuple[str, ...] = (
    # English
    "Software engineering, computer programming, source code, algorithms, data structures, debugging, and APIs",
    "Cloud computing, containers, server clusters, deployment orchestration, and DevOps infrastructure",
    "Relational databases, SQL queries, indexing, data pipelines, and storage engines",
    "Computer networking, encryption protocols, authentication, firewalls, and cybersecurity",
    "Operating system kernels, memory allocation, process scheduling, and file systems",
    "Pure mathematics, probability theory, linear algebra, calculus, and statistical hypothesis testing",
    "Physics, mechanics, optics, electricity, astronomy, and non-agricultural physical science",
    "Finance, banking, stock markets, sports, movies, politics, travel, and everyday trivia",
    # Hindi
    "सॉफ्टवेयर इंजीनियरिंग, कंप्यूटर प्रोग्रामिंग, कोड, एल्गोरिदम, डेटा संरचना और डेटाबेस प्रणाली",
    "क्लाउड सर्वर, नेटवर्क सुरक्षा, एन्क्रिप्शन, ऑपरेटिंग सिस्टम और तकनीकी बुनियादी ढांचा",
    "गणित, सांख्यिकी, भौतिक विज्ञान, वित्त, खेल, फिल्में और सामान्य तकनीकी प्रश्न",
    # Telugu
    "సాఫ్ట్‌వేర్ ఇంజనీరింగ్, కంప్యూటర్ ప్రోగ్రామింగ్, కోడ్, అల్గారిథమ్స్, డేటా స్ట్రక్చర్స్ మరియు డేటాబేస్ సిస్టమ్స్",
    "క్లౌడ్ సర్వర్లు, నెట్‌వర్క్ భద్రత, ఎన్‌క్రిప్షన్, ఆపరేటింగ్ సిస్టమ్స్ మరియు సాంకేతిక సమస్యలు",
    "గణితం, సాంఖ్యక శాస్త్రం, భౌతిక శాస్త్రం, ఆర్థిక రంగం, క్రీడలు మరియు సాధారణ ప్రశ్నలు",
)

_INTENT_MESSAGES: Dict[str, str] = {
    "out_of_domain": (
        "This question appears to be outside KisanAI's tomato agriculture scope. "
        "Please ask about tomato leaf symptoms, diseases, pests, or crop care."
    ),
    "ambiguous": (
        "KisanAI could not reliably confirm whether this question is about tomato diseases "
        "or crop care. Please rephrase with clear details about your tomato plant or leaf symptoms."
    ),
}


@dataclass(frozen=True)
class QueryIntentResult:
    """Result of evaluating whether a query is agricultural/tomato in-domain."""

    status: QueryIntentStatus
    intent_score: Optional[float]  # Contrastive cosine margin (pos - neg); NOT a probability.
    max_pos_similarity: Optional[float] = None
    max_neg_similarity: Optional[float] = None
    message: Optional[str] = None


def _dot(a: Sequence[float], b: Sequence[float]) -> float:
    return sum(float(x) * float(y) for x, y in zip(a, b))


def _top_k_mean(values: Sequence[float], k: int) -> float:
    if not values:
        return 0.0
    k_eff = max(1, min(k, len(values)))
    return sum(sorted(values, reverse=True)[:k_eff]) / float(k_eff)


class ContrastiveQueryIntentGate:
    """Thread-safe lazy anchor cache over an EmbeddingService (no extra model weights)."""

    def __init__(
        self,
        positive_anchors: Sequence[str] = POSITIVE_DOMAIN_ANCHORS,
        negative_anchors: Sequence[str] = NEGATIVE_DOMAIN_ANCHORS,
        top_k_anchors: Optional[int] = None,
        accept_margin: Optional[float] = None,
        reject_margin: Optional[float] = None,
        min_pos_similarity: Optional[float] = None,
    ) -> None:
        self.positive_anchors = tuple(positive_anchors)
        self.negative_anchors = tuple(negative_anchors)
        self.top_k_anchors = (
            top_k_anchors if top_k_anchors is not None else settings.QUERY_OOD_TOP_K_ANCHORS
        )
        self.accept_margin = (
            accept_margin if accept_margin is not None else settings.QUERY_OOD_ACCEPT_MARGIN
        )
        self.reject_margin = (
            reject_margin if reject_margin is not None else settings.QUERY_OOD_REJECT_MARGIN
        )
        self.min_pos_similarity = (
            min_pos_similarity
            if min_pos_similarity is not None
            else settings.QUERY_OOD_MIN_POS_SIMILARITY
        )
        self._lock = threading.Lock()
        self._cache: Dict[int, Tuple[List[List[float]], List[List[float]]]] = {}

    def _get_anchor_vectors(
        self, embedder: EmbeddingService
    ) -> Tuple[List[List[float]], List[List[float]]]:
        key = id(embedder)
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        with self._lock:
            cached = self._cache.get(key)
            if cached is not None:
                return cached
            # Symmetric query: -> query: embedding matches E5 calibration (see Step 5 report).
            pos_vecs = [embedder.embed_query(text) for text in self.positive_anchors]
            neg_vecs = [embedder.embed_query(text) for text in self.negative_anchors]
            self._cache[key] = (pos_vecs, neg_vecs)
            return pos_vecs, neg_vecs

    def evaluate(
        self,
        query_embedding: Sequence[float],
        embedder: EmbeddingService,
    ) -> QueryIntentResult:
        """Score an already-embedded query against positive and negative domain anchors."""
        if not query_embedding or not all(math.isfinite(float(v)) for v in query_embedding):
            return QueryIntentResult(
                status="ambiguous",
                intent_score=None,
                message=_INTENT_MESSAGES["ambiguous"],
            )

        pos_vecs, neg_vecs = self._get_anchor_vectors(embedder)
        pos_sims = [_dot(query_embedding, pv) for pv in pos_vecs]
        neg_sims = [_dot(query_embedding, nv) for nv in neg_vecs]

        pos_score = _top_k_mean(pos_sims, self.top_k_anchors)
        neg_score = _top_k_mean(neg_sims, self.top_k_anchors)
        margin = round(pos_score - neg_score, 6)
        max_pos = round(max(pos_sims), 6) if pos_sims else None
        max_neg = round(max(neg_sims), 6) if neg_sims else None

        if margin <= self.reject_margin:
            return QueryIntentResult(
                status="out_of_domain",
                intent_score=margin,
                max_pos_similarity=max_pos,
                max_neg_similarity=max_neg,
                message=_INTENT_MESSAGES["out_of_domain"],
            )

        if margin >= self.accept_margin and (
            max_pos is not None and max_pos >= self.min_pos_similarity
        ):
            return QueryIntentResult(
                status="in_domain",
                intent_score=margin,
                max_pos_similarity=max_pos,
                max_neg_similarity=max_neg,
            )

        return QueryIntentResult(
            status="ambiguous",
            intent_score=margin,
            max_pos_similarity=max_pos,
            max_neg_similarity=max_neg,
            message=_INTENT_MESSAGES["ambiguous"],
        )


_gate_lock = threading.Lock()
_gate_instance: Optional[ContrastiveQueryIntentGate] = None


def get_query_intent_gate() -> ContrastiveQueryIntentGate:
    """Return the lazily initialized singleton ContrastiveQueryIntentGate."""
    global _gate_instance
    if _gate_instance is None:
        with _gate_lock:
            if _gate_instance is None:
                _gate_instance = ContrastiveQueryIntentGate()
    return _gate_instance


def reset_query_intent_gate() -> None:
    """Clear cached domain anchor vectors and singleton instance."""
    global _gate_instance
    with _gate_lock:
        _gate_instance = None
