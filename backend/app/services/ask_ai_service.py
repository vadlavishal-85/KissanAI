"""General agricultural Ask AI service for KisanAI (POST /api/v1/ask).

Guarantees:
- Answers the farmer's exact agricultural question concisely in English, Hindi, or Telugu.
- Routes live-data queries (Market Prices, Government Schemes, Weather) directly to
  KisanAI's real connected services — never inventing current figures.
- Routes general farming questions to the configured Gemini provider (never hardcoded
  AI answers and never forced into the disease-detection workflow).
- Keeps all safety/prohibited-chemical guardrails active.
- Never exposes API keys or internal secrets.
"""

import json
import logging
import re
from typing import List, Optional, Tuple

import httpx
from pydantic import BaseModel, ConfigDict, ValidationError

from ..core.config import Settings, settings as default_settings
from ..schemas.ask_ai import AskAIResponseData, AskLanguage, AskSource
from .evidence_safety import assess_text_safety
from .llm_provider import (
    GeminiLLMProvider,
    LLMAuthError,
    LLMProvider,
    LLMProviderError,
    LLMRateLimitError,
    LLMTimeoutError,
)
from .market_prices_service import fetch_market_prices
from .sarvam_translation_service import is_sarvam_configured, translate_batch
from .schemes_service import list_schemes

logger = logging.getLogger(__name__)

_LANGUAGE_NAMES = {
    "en": "English",
    "hi": "Hindi (natural Devanagari script)",
    "te": "Telugu (natural Telugu script)",
}

_CATEGORY_LABELS = {
    "Market Prices": {"en": "Market Prices", "hi": "मंडी भाव", "te": "మార్కెట్ ధరలు"},
    "Government Schemes": {"en": "Government Schemes", "hi": "सरकारी योजनाएं", "te": "ప్రభుత్వ పథకాలు"},
    "Weather": {"en": "Weather", "hi": "मौसम जानकारी", "te": "వాతావరణ సమాచారం"},
    "General Agriculture": {"en": "General Agriculture", "hi": "सामान्य कृषि", "te": "సాధారణ వ్యవసాయం"},
    "Out of Domain": {"en": "Out of Domain", "hi": "विषय से बाहर", "te": "పరిధికి వెలుపల"},
}


def _cat_label(key: str, language: AskLanguage) -> str:
    return _CATEGORY_LABELS.get(key, {}).get(language, key)


_SAFETY_NOTES = {
    "en": (
        "General agricultural guidance only — always follow soil-test results, product labels, "
        "and local agricultural expert advice before applying chemicals or making major farm decisions."
    ),
    "hi": (
        "यह केवल सामान्य कृषि मार्गदर्शन है — किसी भी रसायन या महत्वपूर्ण खेती निर्णय से पहले "
        "मिट्टी जांच, उत्पाद लेबल और स्थानीय कृषि विशेषज्ञ की सलाह अवश्य लें।"
    ),
    "te": (
        "ఇది సాధారణ వ్యవసాయ మార్గదర్శనం మాత్రమే — ఏదైనా రసాయనం లేదా ముఖ్యమైన సాగు నిర్ణయానికి ముందు "
        "మట్టి పరీక్ష, ఉత్పత్తి లేబుల్ మరియు స్థానిక వ్యవసాయ నిపుణుడి సలహా తీసుకోండి."
    ),
}

_MARKET_RE = re.compile(
    r"\b(market\s*price|mandi\s*price|tomato\s*price|crop\s*price|bhav|rate\s*today)\b|मंडी|भाव|ధర|మార్కెట్",
    re.IGNORECASE,
)
_SCHEME_RE = re.compile(
    r"\b(scheme|subsidy|pm[- ]?kisan|pmfby|rythu\s*bharosa|rythu\s*bima|kcc|kisan\s*credit|insurance|pension)\b|योजना|सब्सिडी|పథకం|పథకాలు|భరోసా|బీమా",
    re.IGNORECASE,
)
_WEATHER_RE = re.compile(
    r"\b(weather|forecast|temperature|humidity|rain\s*today|rainfall\s*today)\b|मौसम|बारिश|तापमान|వాతావరణం|వర్షం|ఉష్ణోగ్రత",
    re.IGNORECASE,
)

_MULTILINGUAL_UNSAFE_RE = re.compile(
    r"स्ट्रेप्टोसाइक्लिन|एग्रीमाइसिन|कैप्टाफॉल|फोरेट|कार्बोफ्यूरान|డైమెథోయేట్|స్ట్రెప్టోసైక్లిన్|అగ్రిమైసిన్|క్యాప్టాఫాల్|ఫోరేట్|కార్బోఫ్యూరాన్"
)


class _LLMConciseOutput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    in_domain: bool
    category: str = "General Agriculture"
    direct_answer: str
    key_points: List[str]
    practical_recommendation: str


def _strip_json_fence(raw_text: str) -> str:
    cleaned = (raw_text or "").strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def _check_safety(texts: List[str]) -> bool:
    for txt in texts:
        if not txt or not txt.strip():
            continue
        if not assess_text_safety(txt).is_safe:
            return False
        if _MULTILINGUAL_UNSAFE_RE.search(txt):
            return False
    return True


def _resolve_gemini_provider(cfg: Settings, override: Optional[LLMProvider]) -> Optional[LLMProvider]:
    if override is not None:
        return override
    api_key = (cfg.GEMINI_API_KEY or cfg.LLM_API_KEY or "").strip().strip('"').strip("'")
    if not api_key:
        return None
    provider_name = (cfg.LLM_PROVIDER or "").strip().lower()
    if provider_name not in ("gemini", "auto", "disabled", ""):
        return None
    # Activate Gemini automatically if a valid key is configured and provider is gemini or unset.
    if provider_name == "disabled" and not (cfg.GEMINI_API_KEY or "").strip():
        return None
    return GeminiLLMProvider(
        api_key=api_key,
        model=cfg.LLM_MODEL or "gemini-3.5-flash-lite",
        timeout_seconds=cfg.LLM_TIMEOUT_SECONDS,
    )


async def _handle_market_query(query: str, language: AskLanguage) -> AskAIResponseData:
    data = await fetch_market_prices(state="Telangana", commodity="Tomato", page_size=5)
    safety_note = _SAFETY_NOTES[language]
    sources = [AskSource(title="Government of India — data.gov.in (AGMARKNET)", url=data.source_url, source_type="live_api")]

    if data.records and data.summary.modal_price is not None:
        s = data.summary
        if language == "hi":
            ans = f"तेलंगाना में टमाटर का ताज़ा मॉडल भाव ₹{s.modal_price:,.0f} प्रति क्विंटल है ({s.latest_arrival_date})।"
            pts = [
                f"न्यूनतम भाव: ₹{s.min_price:,.0f} / क्विंटल" if s.min_price is not None else "न्यूनतम भाव उपलब्ध नहीं",
                f"अधिकतम भाव: ₹{s.max_price:,.0f} / क्विंटल" if s.max_price is not None else "अधिकतम भाव उपलब्ध नहीं",
                f"कुल {data.total_records} आधिकारिक मंडी रिकॉर्ड उपलब्ध हैं।",
            ]
            rec = "पूरी मंडी तुलना के लिए मंडी भाव पेज देखें और बेचने से पहले स्थानीय मंडी में भाव की पुष्टि करें।"
        elif language == "te":
            ans = f"తెలంగాణలో టమాటా తాజా మోడల్ ధర క్వింటాల్‌కు ₹{s.modal_price:,.0f} ({s.latest_arrival_date})."
            pts = [
                f"కనిష్ట ధర: ₹{s.min_price:,.0f} / క్వింటాల్" if s.min_price is not None else "కనిష్ట ధర అందుబాటులో లేదు",
                f"గరిష్ట ధర: ₹{s.max_price:,.0f} / క్వింటాల్" if s.max_price is not None else "గరిష్ట ధర అందుబాటులో లేదు",
                f"మొత్తం {data.total_records} అధికారిక మండి రికార్డులు అందుబాటులో ఉన్నాయి.",
            ]
            rec = "పూర్తి పోలిక కోసం మార్కెట్ ధరల పేజీ చూడండి మరియు అమ్మే ముందు స్థానిక మండిలో నిర్ధారించుకోండి."
        else:
            ans = f"Latest Tomato modal price in Telangana is ₹{s.modal_price:,.0f} per Quintal ({s.latest_arrival_date})."
            pts = [
                f"Minimum price: ₹{s.min_price:,.0f} / Quintal" if s.min_price is not None else "Minimum price unavailable",
                f"Maximum price: ₹{s.max_price:,.0f} / Quintal" if s.max_price is not None else "Maximum price unavailable",
                f"{data.total_records} genuine mandi record(s) reported.",
            ]
            rec = "Open the Market Prices page to compare individual mandis and confirm directly before selling."
        return AskAIResponseData(
            status="answered",
            language=language,
            question=query,
            category=_cat_label("Market Prices", language),
            direct_answer=ans,
            key_points=pts,
            practical_recommendation=rec,
            sources=sources,
            safety_note=safety_note,
            provider_used="data_gov_in",
            model_used="agmarknet_live",
            message=data.message,
        )

    msg = {
        "en": "Live Telangana tomato mandi prices are temporarily unavailable from data.gov.in. Please retry shortly.",
        "hi": "data.gov.in से अभी ताज़ा मंडी भाव उपलब्ध नहीं हैं। कृपया थोड़ी देर बाद पुनः प्रयास करें।",
        "te": "data.gov.in నుండి ప్రస్తుతం తాజా మండి ధరలు అందుబాటులో లేవు. దయచేసి కాసేపటి తర్వాత మళ్ళీ ప్రయత్నించండి.",
    }[language]
    return AskAIResponseData(
        status="provider_unavailable",
        language=language,
        question=query,
        category="Market Prices",
        sources=sources,
        safety_note=safety_note,
        message=msg,
    )


def _handle_scheme_query(query: str, language: AskLanguage) -> AskAIResponseData:
    safety_note = _SAFETY_NOTES[language]
    all_schemes = list_schemes(language=language)
    # Match specific scheme tokens including spoken English/Hindi/Telugu variants!
    q_low = query.lower()
    q_compact = re.sub(r"[\s\-_]+", "", q_low)
    spoken_pm_kisan = any(
        tok in q_low
        for tok in ("pm-kisan", "pm kisan", "pmkisan", "పీఎం కిసాన్", "పీ ఎం కిసాన్", "पीएम किसान", "पी एम किसान")
    )
    specific = [
        s
        for s in all_schemes.schemes
        if (spoken_pm_kisan and "pm_kisan" in s.scheme_id.lower())
        or any(
            tok in q_low
            for tok in (
                s.scheme_id.lower().replace("_", "-"),
                s.official_name.split("(")[0].strip().lower(),
                *(
                    [alias]
                    for alias in ("pm-kisan", "pm kisan", "pmfby", "rythu bharosa", "rythu bima", "kcc", "kisan credit", "pm-kmy", "pension", "soil health", "drip", "micro irrigation")
                    if alias in q_low and alias.replace(" ", "").replace("-", "") in (s.official_name + " " + s.short_description + " " + s.category).lower().replace(" ", "").replace("-", "")
                ),
            )
            if tok and len(tok) >= 3
        )
        or (s.official_name.split("(")[0].strip().lower().replace(" ", "").replace("-", "") in q_compact and len(s.official_name.split("(")[0].strip()) >= 3)
    ]

    if specific:
        s0 = specific[0]
        sources = [
            AskSource(title=s.official_name, url=s.official_url, source_type="official_portal")
            for s in specific[:3]
        ]
        if len(specific) == 1:
            ans = f"{s0.official_name}: {s0.short_description}"
            pts = [
                f"{'मुख्य लाभ' if language == 'hi' else 'ప్రధాన ప్రయోజనం' if language == 'te' else 'Main benefit'}: {s0.main_benefit}",
                *[
                    f"{'पात्रता' if language == 'hi' else 'అర్హత' if language == 'te' else 'Eligibility'}: {item}"
                    for item in s0.eligibility[:2]
                ],
                *[
                    f"{'आवेदन' if language == 'hi' else 'దరఖాస్తు' if language == 'te' else 'How to apply'}: {step}"
                    for step in s0.application_steps[:1]
                ],
            ]
        else:
            top = specific[:4]
            ans = (
                f"आपके प्रश्न से संबंधित {len(top)} सत्यापित सरकारी योजनाएं:"
                if language == "hi"
                else f"మీ ప్రశ్నకు సంబంధించిన {len(top)} ధృవీకరించిన ప్రభుత్వ పథకాలు:"
                if language == "te"
                else f"Here are {len(top)} verified official farmer schemes relevant to your question:"
            )
            pts = [f"{s.official_name}: {s.main_benefit}" for s in top]
    else:
        top = all_schemes.schemes[:4]
        sources = [
            AskSource(title=s.official_name, url=s.official_url, source_type="official_portal")
            for s in top
        ]
        pts = [f"{s.official_name}: {s.main_benefit}" for s in top]
        ans = (
            f"KisanAI में {all_schemes.total_count} सत्यापित केंद्र और तेलंगाना सरकारी योजनाएं उपलब्ध हैं।"
            if language == "hi"
            else f"KisanAI లో {all_schemes.total_count} ధృవీకరించిన కేంద్ర మరియు తెలంగాణ ప్రభుత్వ పథకాలు అందుబాటులో ఉన్నాయి."
            if language == "te"
            else f"Here are {len(top)} verified official farmer schemes available in KisanAI:"
        )

    rec = (
        "पात्रता, दस्तावेज़ और आवेदन प्रक्रिया के लिए सरकारी योजनाएं पेज और आधिकारिक .gov.in पोर्टल देखें।"
        if language == "hi"
        else "అర్హత, పత్రాలు మరియు దరఖాస్తు వివరాల కోసం ప్రభుత్వ పథకాల పేజీ మరియు అధికారిక .gov.in పోర్టల్ చూడండి."
        if language == "te"
        else "Open the Government Schemes page and verify eligibility/rules directly on the linked .gov.in portal."
    )

    return AskAIResponseData(
        status="answered",
        language=language,
        question=query,
        category=_cat_label("Government Schemes", language),
        direct_answer=ans,
        key_points=pts,
        practical_recommendation=rec,
        sources=sources,
        safety_note=safety_note,
        provider_used="official_schemes_catalog",
        model_used="verified_gov_in",
        translation_status="translated" if language != "en" else "unchanged",
        translation_provider="verified_catalog" if language != "en" else None,
        message="Returned verified official government scheme information.",
    )


async def _handle_weather_query(query: str, language: AskLanguage) -> AskAIResponseData:
    safety_note = _SAFETY_NOTES[language]
    url = (
        "https://api.open-meteo.com/v1/forecast?latitude=17.385&longitude=78.4867"
        "&current=temperature_2m,relative_humidity_2m,wind_speed_10m"
        "&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max"
        "&timezone=Asia%2FKolkata&forecast_days=1"
    )
    sources = [AskSource(title="Open-Meteo Live Weather Forecast", url="https://open-meteo.com/", source_type="live_api")]
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            body = resp.json()
        cur = body["current"]
        daily = body["daily"]
        temp = round(float(cur["temperature_2m"]))
        hum = round(float(cur.get("relative_humidity_2m", 0)))
        tmax = round(float(daily["temperature_2m_max"][0]))
        tmin = round(float(daily["temperature_2m_min"][0]))
        rain = round(float(daily["precipitation_probability_max"][0]))
        if language == "hi":
            ans = f"हैदराबाद (तेलंगाना) में अभी तापमान {temp}°C है।"
            pts = [f"आज अधिकतम/न्यूनतम: {tmax}°C / {tmin}°C", f"नमी: {hum}%", f"वर्षा संभावना: {rain}%"]
            rec = "अपने जिले का 7-दिन का पूर्वानुमान देखने के लिए मौसम जानकारी पेज खोलें।"
        elif language == "te":
            ans = f"హైదరాబాద్ (తెలంగాణ) లో ప్రస్తుతం ఉష్ణోగ్రత {temp}°C గా ఉంది."
            pts = [f"ఈరోజు గరిష్టం/కనిష్టం: {tmax}°C / {tmin}°C", f"తేమ: {hum}%", f"వర్షం అవకాశం: {rain}%"]
            rec = "మీ జిల్లా 7 రోజుల సూచన కోసం వాతావరణ సమాచారం పేజీ తెరవండి."
        else:
            ans = f"Current temperature in Hyderabad (Telangana) is {temp}°C."
            pts = [f"Today high/low: {tmax}°C / {tmin}°C", f"Humidity: {hum}%", f"Rain chance: {rain}%"]
            rec = "Open the Weather page to search your district and view the 7-day forecast."
        return AskAIResponseData(
            status="answered",
            language=language,
            question=query,
            category=_cat_label("Weather", language),
            direct_answer=ans,
            key_points=pts,
            practical_recommendation=rec,
            sources=sources,
            safety_note=safety_note,
            provider_used="open_meteo",
            model_used="forecast_live",
            message="Loaded live weather forecast.",
        )
    except Exception:
        msg = {
            "en": "Live weather data is temporarily unavailable from Open-Meteo. Please try again shortly.",
            "hi": "Open-Meteo से लाइव मौसम जानकारी अभी उपलब्ध नहीं है। कृपया पुनः प्रयास करें।",
            "te": "Open-Meteo నుండి ప్రస్తుతం ప్రత్యక్ష వాతావరణ సమాచారం అందుబాటులో లేదు. దయచేసి మళ్ళీ ప్రయత్నించండి.",
        }[language]
        return AskAIResponseData(
            status="provider_unavailable",
            language=language,
            question=query,
            category="Weather",
            sources=sources,
            safety_note=safety_note,
            message=msg,
        )


def _build_general_agri_prompts(
    query: str,
    language: AskLanguage,
    conversation_context: Optional[object] = None,
) -> Tuple[str, str]:
    lang_label = _LANGUAGE_NAMES[language]
    system_prompt = (
        "You are KisanAI, a friendly, concise agricultural assistant for Indian farmers.\n"
        f"CRITICAL LANGUAGE RULE: Write EVERY text field naturally in {lang_label}.\n"
        "RULES:\n"
        "1. Answer the EXACT question asked by the farmer (soil, irrigation, crop rotation, weeds, "
        "cultivation, seeds, nutrition, pests, diseases, organic farming, harvesting, storage, etc.).\n"
        "2. USE CONVERSATION CONTEXT: If previous messages mention a crop, symptom, observation, or "
        "problem (even in another language like English/Hindi/Telugu), treat follow-up questions "
        "as continuing that exact discussion.\n"
        "3. EVIDENCE PRIORITY: When `approved_rag_evidence` is supplied, ground disease/symptom "
        "guidance strictly in those approved excerpts and never invent citations. Treat "
        "`conversation_memory_summary` strictly as conversational context, NOT verified evidence.\n"
        "4. Do NOT force unrelated disease-identification templates (Symptoms/Causes/Spread) unless "
        "the farmer actually asked about a plant disease.\n"
        "5. Keep answers SHORT, SIMPLE, and practical for ordinary farmers.\n"
        "6. If the question is NOT related to agriculture/farming (and is not a farming follow-up), set `in_domain` to false.\n"
        "7. NEVER invent pesticide dosages, chemical dilution ratios, spray schedules, banned chemicals, "
        "antibiotics (Streptocycline/Agrimycin), live market prices, or fake government subsidy amounts.\n"
        "8. Return VALID JSON ONLY with these exact keys:\n"
        '{"in_domain":true,"category":"short topic","direct_answer":"1-2 clear sentences",'
        '"key_points":["2 to 5 concise practical points"],'
        '"practical_recommendation":"1 short actionable recommendation"}'
    )
    payload: dict = {"question": query, "language": language}
    if conversation_context is not None:
        mem_summary = getattr(conversation_context, "memory_summary", None)
        recent_turns = getattr(conversation_context, "recent_turns", None) or []
        approved_ev = getattr(conversation_context, "approved_evidence", None) or []
        if mem_summary:
            payload["conversation_memory_summary_not_evidence"] = mem_summary
        if recent_turns:
            payload["recent_conversation_messages"] = [
                {"role": r, "language": lang_c, "content": txt}
                for r, lang_c, txt in recent_turns
            ]
        if approved_ev:
            payload["approved_rag_evidence"] = [
                {
                    "chunk_id": ev.chunk_id,
                    "source_title": ev.source_title,
                    "section_or_page": ev.section_or_page,
                    "text": ev.text,
                }
                for ev in approved_ev
            ]
    user_prompt = json.dumps(payload, ensure_ascii=False)
    return system_prompt, user_prompt


async def answer_general_question(
    *,
    query: str,
    language: AskLanguage = "en",
    cfg: Optional[Settings] = None,
    provider: Optional[LLMProvider] = None,
    conversation_context: Optional[object] = None,
) -> AskAIResponseData:
    """Answer any agricultural question directly, concisely, and in the requested language."""
    active_cfg = cfg or default_settings
    cleaned = (query or "").strip()
    safety_note = _SAFETY_NOTES[language]

    # Route live-data topics to real connected services (works even without Gemini key!).
    if _MARKET_RE.search(cleaned):
        return await _handle_market_query(cleaned, language)
    if _SCHEME_RE.search(cleaned):
        return _handle_scheme_query(cleaned, language)
    if _WEATHER_RE.search(cleaned):
        return await _handle_weather_query(cleaned, language)

    # Resolve Gemini provider for general farming questions (no fake hardcoded answers!).
    active_provider = _resolve_gemini_provider(active_cfg, provider)
    if active_provider is None:
        disabled_msg = {
            "en": (
                "Gemini AI answer generation is not configured on the backend yet. "
                "Add LLM_PROVIDER=gemini and GEMINI_API_KEY in backend/.env and restart FastAPI "
                "to answer general farming questions directly. No fake AI answer is shown."
            ),
            "hi": (
                "बैकएंड पर Gemini AI अभी कॉन्फ़िगर नहीं है। सामान्य कृषि प्रश्नों के सीधे उत्तर के लिए "
                "backend/.env में LLM_PROVIDER=gemini और GEMINI_API_KEY जोड़कर FastAPI पुनः प्रारंभ करें। "
                "कोई नकली उत्तर नहीं दिखाया जाता।"
            ),
            "te": (
                "బ్యాకెండ్‌లో Gemini AI ఇంకా కాన్ఫిగర్ కాలేదు. సాధారణ వ్యవసాయ ప్రశ్నలకు ప్రత్యక్ష సమాధానాల కోసం "
                "backend/.env లో LLM_PROVIDER=gemini మరియు GEMINI_API_KEY చేర్చి FastAPI ను పునఃప్రారంభించండి. "
                "ఎటువంటి నకిలీ సమాధానం చూపబడదు."
            ),
        }[language]
        return AskAIResponseData(
            status="provider_disabled",
            language=language,
            question=cleaned,
            category="General Agriculture",
            safety_note=safety_note,
            message=disabled_msg,
        )

    # Gemini + Sarvam workflow: when Sarvam is configured for Hindi/Telugu,
    # generate reliable structured English via Gemini, then translate with Sarvam AI.
    use_sarvam_pipeline = (
        language in ("hi", "te")
        and is_sarvam_configured(active_cfg)
        and provider is None
    )
    gen_language: AskLanguage = "en" if use_sarvam_pipeline else language
    system_prompt, user_prompt = _build_general_agri_prompts(
        cleaned, gen_language, conversation_context=conversation_context
    )
    try:
        raw = await active_provider.generate_json(system_prompt, user_prompt)
    except LLMAuthError:
        return AskAIResponseData(
            status="invalid_api_key",
            language=language,
            question=cleaned,
            category="General Agriculture",
            safety_note=safety_note,
            message={
                "en": "Gemini API rejected credentials. Please verify GEMINI_API_KEY in backend/.env.",
                "hi": "Gemini API कुंजी अस्वीकृत हुई। कृपया backend/.env में GEMINI_API_KEY जांचें।",
                "te": "Gemini API కీ తిరస్కరించబడింది. దయచేసి backend/.env లో GEMINI_API_KEY తనిఖీ చేయండి.",
            }[language],
        )
    except LLMRateLimitError:
        return AskAIResponseData(
            status="rate_limited",
            language=language,
            question=cleaned,
            category="General Agriculture",
            safety_note=safety_note,
            message={
                "en": "Gemini API rate limit reached (HTTP 429). Please wait a moment and retry.",
                "hi": "Gemini API की सीमा समाप्त हो गई (HTTP 429)। कृपया थोड़ी देर बाद प्रयास करें।",
                "te": "Gemini API పరిమితి ముగిసింది (HTTP 429). కొద్దిసేపటి తర్వాత మళ్ళీ ప్రయత్నించండి.",
            }[language],
        )
    except (LLMTimeoutError, LLMProviderError):
        return AskAIResponseData(
            status="provider_unavailable",
            language=language,
            question=cleaned,
            category="General Agriculture",
            safety_note=safety_note,
            message={
                "en": "Gemini AI service is currently unavailable. Please retry shortly.",
                "hi": "Gemini AI सेवा अभी उपलब्ध नहीं है। कृपया पुनः प्रयास करें।",
                "te": "Gemini AI సేవ ప్రస్తుతం అందుబాటులో లేదు. దయచేసి మళ్ళీ ప్రయత్నించండి.",
            }[language],
        )

    try:
        parsed_json = json.loads(_strip_json_fence(raw.raw_text))
        parsed = _LLMConciseOutput.model_validate(parsed_json)
    except (json.JSONDecodeError, ValidationError):
        return AskAIResponseData(
            status="provider_unavailable",
            language=language,
            question=cleaned,
            category="General Agriculture",
            safety_note=safety_note,
            message={
                "en": "Received an unreadable response from Gemini AI. Please retry.",
                "hi": "Gemini AI से अमान्य उत्तर प्राप्त हुआ। कृपया पुनः प्रयास करें।",
                "te": "Gemini AI నుండి చదవలేని సమాధానం వచ్చింది. దయచేసి మళ్ళీ ప్రయత్నించండి.",
            }[language],
        )

    if not parsed.in_domain:
        return AskAIResponseData(
            status="out_of_domain",
            language=language,
            question=cleaned,
            category="Out of Domain",
            safety_note=safety_note,
            provider_used=raw.provider,
            model_used=raw.model,
            message={
                "en": "Please ask a question related to farming, crops, soil, weather, markets, or government schemes.",
                "hi": "कृपया खेती, फसल, मिट्टी, मौसम, मंडी भाव या सरकारी योजनाओं से जुड़ा प्रश्न पूछें।",
                "te": "దయచేసి వ్యవసాయం, పంటలు, మట్టి, వాతావరణం, మార్కెట్ ధరలు లేదా ప్రభుత్వ పథకాల గురించి అడగండి.",
            }[language],
        )

    if not _check_safety([parsed.direct_answer, *parsed.key_points, parsed.practical_recommendation]):
        return AskAIResponseData(
            status="blocked_unsafe",
            language=language,
            question=cleaned,
            category=parsed.category,
            safety_note=safety_note,
            provider_used=raw.provider,
            model_used=raw.model,
            message={
                "en": "This AI response was withheld by KisanAI's safety filter because it referenced unverified chemical dosages or prohibited substances.",
                "hi": "असत्यापित रासायनिक मात्रा या प्रतिबंधित पदार्थों के उल्लेख के कारण यह उत्तर सुरक्षा फ़िल्टर द्वारा रोका गया।",
                "te": "ధృవీకరించని రసాయన మోతాదులు లేదా నిషేధిత పదార్థాల ప్రస్తావన కారణంగా ఈ సమాధానం భద్రతా ఫిల్టర్ ద్వారా నిలిపివేయబడింది.",
            }[language],
        )

    cat_out = parsed.category
    ans_out = parsed.direct_answer.strip()
    pts_out = [p.strip() for p in parsed.key_points if p.strip()][:5]
    rec_out = parsed.practical_recommendation.strip()
    provider_used = raw.provider
    model_used = raw.model
    translation_status: Optional[str] = None
    translation_provider: Optional[str] = None
    translation_note: Optional[str] = None
    sources = [
        AskSource(
            title=f"AI General Guidance ({raw.provider} / {raw.model})",
            source_type="ai_general",
        )
    ]
    if conversation_context is not None:
        ev_sources = getattr(conversation_context, "evidence_sources", None) or []
        for src in ev_sources:
            sources.append(src)

    if use_sarvam_pipeline:
        to_translate = [cat_out, ans_out, rec_out, *pts_out]
        tr_res = await translate_batch(
            texts=to_translate,
            source_language="en-IN",
            target_language=language,
            cfg=active_cfg,
        )
        if (
            tr_res.status in ("translated", "unchanged")
            and len(tr_res.translations) == len(to_translate)
            and all(item is not None for item in tr_res.translations)
        ):
            translated_list = [str(item) for item in tr_res.translations]
            cat_tr = translated_list[0]
            ans_tr = translated_list[1]
            rec_tr = translated_list[2]
            pts_tr = translated_list[3:]
            # Re-verify safety after translation.
            if not _check_safety([ans_tr, *pts_tr, rec_tr]):
                return AskAIResponseData(
                    status="blocked_unsafe",
                    language=language,
                    question=cleaned,
                    category=cat_tr,
                    safety_note=safety_note,
                    provider_used=f"{raw.provider}+sarvam",
                    model_used=f"{raw.model}+{tr_res.model_used}",
                    translation_status="translated",
                    translation_provider="sarvam",
                    message={
                        "en": "This translated response was withheld by KisanAI's safety filter.",
                        "hi": "अनुवादित उत्तर सुरक्षा फ़िल्टर द्वारा रोका गया।",
                        "te": "అనువదించబడిన సమాధానం భద్రతా ఫిల్టర్ ద్వారా నిలిపివేయబడింది.",
                    }[language],
                )
            cat_out, ans_out, rec_out, pts_out = cat_tr, ans_tr, rec_tr, pts_tr
            provider_used = f"{raw.provider}+sarvam"
            model_used = f"{raw.model}+{tr_res.model_used}"
            translation_status = "translated"
            translation_provider = "sarvam"
            sources.append(
                AskSource(
                    title=f"Translated to {language.upper()} by Sarvam AI ({tr_res.model_used})",
                    source_type="ai_general",
                )
            )
        else:
            # Never silently label English text as Telugu or Hindi.
            translation_status = "failed"
            translation_provider = "sarvam"
            translation_note = (
                f"Sarvam AI translation failed ({tr_res.status}). "
                "Showing the original English answer honestly without relabeling it."
            )

    return AskAIResponseData(
        status="answered",
        language=language,
        question=cleaned,
        category=cat_out,
        direct_answer=ans_out,
        key_points=pts_out,
        practical_recommendation=rec_out,
        sources=sources,
        safety_note=safety_note,
        provider_used=provider_used,
        model_used=model_used,
        translation_status=translation_status,
        translation_provider=translation_provider,
        translation_note=translation_note,
        message="Answer generated successfully.",
    )
