import { useCallback, useEffect, useState } from 'react';
import {
  AlertCircle,
  ExternalLink,
  Landmark,
  Mic,
  MicOff,
  Pause,
  Play,
  RefreshCw,
  Search,
  ShieldCheck,
  Square,
  Volume2,
  X,
} from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import { useSpeechInput, useSpeechSynthesis } from '../hooks/useSpeechAssistant';
import { ApiClientError, fetchSchemes } from '../services/apiClient';
import type { LanguageCode } from '../types/api';
import type { SchemeLevel, SchemeView } from '../types/schemes';
import '../styles/modules.css';

const PAGE_COPY: Record<
  LanguageCode,
  {
    title: string;
    subtitle: string;
    searchPlaceholder: string;
    allLevels: string;
    centralLabel: string;
    telanganaLabel: string;
    allCategories: string;
    viewDetails: string;
    officialPortal: string;
    listen: string;
    pause: string;
    resume: string;
    stop: string;
    benefitHeading: string;
    verifiedLabel: string;
    noResults: string;
    loading: string;
    about: string;
    eligibility: string;
    documents: string;
    steps: string;
    sourceInfo: string;
    deadlineLabel: string;
    deadlineNone: string;
    statusLabel: string;
    countSuffix: string;
    voiceSearch: string;
  }
> = {
  en: {
    title: 'Government Schemes for Farmers',
    subtitle:
      'Explore verified Central and Telangana agricultural welfare, income support, crop insurance, credit, and soil schemes from official .gov.in portals.',
    searchPlaceholder: 'Search schemes (e.g., PM-KISAN, Rythu Bharosa, insurance, pension)...',
    allLevels: 'All Levels',
    centralLabel: 'Central Govt',
    telanganaLabel: 'Telangana Govt',
    allCategories: 'All Categories',
    viewDetails: 'View Details',
    officialPortal: 'Official Portal',
    listen: 'Listen',
    pause: 'Pause',
    resume: 'Resume',
    stop: 'Stop',
    benefitHeading: 'Main Benefit',
    verifiedLabel: 'Last Verified',
    noResults: 'No schemes matched your search or filter. Try clearing the search box.',
    loading: 'Loading official government schemes...',
    about: 'About This Scheme',
    eligibility: 'Eligibility',
    documents: 'Required Documents',
    steps: 'How to Apply',
    sourceInfo: 'Source & Verification',
    deadlineLabel: 'Application Deadline',
    deadlineNone: 'No fixed deadline listed — verify on official portal.',
    statusLabel: 'Current Status',
    countSuffix: 'official scheme(s)',
    voiceSearch: 'Voice search',
  },
  hi: {
    title: 'किसानों के लिए सरकारी योजनाएं',
    subtitle:
      'आधिकारिक .gov.in पोर्टल से सत्यापित केंद्र और तेलंगाना की आय सहायता, फसल बीमा, ऋण और सिंचाई योजनाएं देखें।',
    searchPlaceholder: 'योजना खोजें (जैसे PM-KISAN, Rythu Bharosa, बीमा, पेंशन)...',
    allLevels: 'सभी स्तर',
    centralLabel: 'केंद्र सरकार',
    telanganaLabel: 'तेलंगाना सरकार',
    allCategories: 'सभी श्रेणियां',
    viewDetails: 'विवरण देखें',
    officialPortal: 'आधिकारिक पोर्टल',
    listen: 'सुनें',
    pause: 'रोकें',
    resume: 'जारी रखें',
    stop: 'बंद करें',
    benefitHeading: 'मुख्य लाभ',
    verifiedLabel: 'अंतिम सत्यापन',
    noResults: 'आपकी खोज से कोई योजना नहीं मिली। कृपया फ़िल्टर बदलकर देखें।',
    loading: 'आधिकारिक सरकारी योजनाएं लोड हो रही हैं...',
    about: 'योजना का परिचय',
    eligibility: 'पात्रता',
    documents: 'आवश्यक दस्तावेज़',
    steps: 'आवेदन प्रक्रिया',
    sourceInfo: 'स्रोत और सत्यापन',
    deadlineLabel: 'आवेदन की अंतिम तिथि',
    deadlineNone: 'कोई निश्चित तिथि उपलब्ध नहीं — आधिकारिक पोर्टल पर जांचें।',
    statusLabel: 'वर्तमान स्थिति',
    countSuffix: 'आधिकारिक योजनाएं',
    voiceSearch: 'आवाज़ से खोजें',
  },
  te: {
    title: 'రైతుల కోసం ప్రభుత్వ పథకాలు',
    subtitle:
      'అధికారిక .gov.in పోర్టల్స్ నుండి ధృవీకరించిన కేంద్ర మరియు తెలంగాణ ఆదాయ సహాయం, పంట బీమా, రుణం మరియు సాగు పథకాలను చూడండి.',
    searchPlaceholder: 'పథకాన్ని వెతకండి (ఉదా., PM-KISAN, Rythu Bharosa, బీమా, పెన్షన్)...',
    allLevels: 'అన్ని స్థాయిలు',
    centralLabel: 'కేంద్ర ప్రభుత్వం',
    telanganaLabel: 'తెలంగాణ ప్రభుత్వం',
    allCategories: 'అన్ని వర్గాలు',
    viewDetails: 'వివరాలు చూడండి',
    officialPortal: 'అధికారిక పోర్టల్',
    listen: 'వినండి',
    pause: 'పాజ్',
    resume: 'కొనసాగించు',
    stop: 'ఆపు',
    benefitHeading: 'ప్రధాన ప్రయోజనం',
    verifiedLabel: 'చివరిగా ధృవీకరించిన తేదీ',
    noResults: 'మీ శోధనకు సరిపోయే పథకాలు కనుగొనబడలేదు. దయచేసి ఫిల్టర్లు మార్చండి.',
    loading: 'అధికారిక ప్రభుత్వ పథకాలు లోడ్ అవుతున్నాయి...',
    about: 'ఈ పథకం గురించి',
    eligibility: 'అర్హత',
    documents: 'అవసరమైన పత్రాలు',
    steps: 'దరఖాస్తు విధానం',
    sourceInfo: 'మూలం మరియు ధృవీకరణ',
    deadlineLabel: 'దరఖాస్తు చివరి తేదీ',
    deadlineNone: 'స్థిర గడువు లేదు — అధికారిక పోర్టల్‌లో తనిఖీ చేయండి.',
    statusLabel: 'ప్రస్తుత స్థితి',
    countSuffix: 'అధికారిక పథకాలు',
    voiceSearch: 'వాయిస్ శోధన',
  },
};

const CATEGORY_LABELS: Record<string, Record<LanguageCode, string>> = {
  'Financial Assistance': { en: 'Financial Assistance', hi: 'वित्तीय सहायता', te: 'ఆర్థిక సహాయం' },
  'Income Support': { en: 'Income Support', hi: 'आय सहायता', te: 'ఆదాయ సహాయం' },
  'Crop Insurance': { en: 'Crop Insurance', hi: 'फसल बीमा', te: 'పంట బీమా' },
  'Loans and Credit': { en: 'Loans and Credit', hi: 'ऋण और क्रेडिट', te: 'రుణం మరియు క్రెడిట్' },
  'Pension': { en: 'Pension', hi: 'पेंशन', te: 'పెన్షన్' },
  'Social Security': { en: 'Social Security', hi: 'सामाजिक सुरक्षा', te: 'సామాజిక భద్రత' },
  'Soil Health': { en: 'Soil Health', hi: 'मृदा स्वास्थ्य', te: 'మట్టి ఆరోగ్యం' },
  'Irrigation': { en: 'Irrigation', hi: 'सिंचाई', te: 'నీటిపారుదల' },
  'Micro Irrigation': { en: 'Micro Irrigation', hi: 'सूक्ष्म सिंचाई', te: 'సూక్ష్మ నీటిపారుదల' },
  'Insurance': { en: 'Insurance', hi: 'बीमा', te: 'బీమా' },
  'Advisory': { en: 'Advisory', hi: 'कृषि सलाह', te: 'వ్యవసాయ సలహా' },
  'Market Access': { en: 'Market Access', hi: 'मंडी पहुंच', te: 'మార్కెట్ సౌకర్యం' },
};

function labelCategory(cat: string, lang: LanguageCode): string {
  return CATEGORY_LABELS[cat]?.[lang] || cat;
}

function buildSpeechSummary(scheme: SchemeView, lang: LanguageCode): string {
  const eligLabel = lang === 'hi' ? 'पात्रता' : lang === 'te' ? 'అర్హత' : 'Eligibility';
  const stepLabel = lang === 'hi' ? 'आवेदन प्रक्रिया' : lang === 'te' ? 'దరఖాస్తు విధానం' : 'How to apply';
  return [
    scheme.official_name,
    scheme.short_description,
    scheme.main_benefit,
    scheme.eligibility.length > 0 ? `${eligLabel}: ${scheme.eligibility.join('. ')}` : '',
    scheme.application_steps.length > 0
      ? `${stepLabel}: ${scheme.application_steps.join('. ')}`
      : '',
  ]
    .filter(Boolean)
    .join('. ');
}

export function SchemesPage() {
  const { language, setLanguage } = useLanguage();
  const copy = PAGE_COPY[language];

  const [level, setLevel] = useState<'all' | SchemeLevel>('all');
  const [category, setCategory] = useState<string>('all');
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [schemes, setSchemes] = useState<SchemeView[]>([]);
  const [categories, setCategories] = useState<string[]>([]);
  const [disclaimer, setDisclaimer] = useState<string>('');
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<SchemeView | null>(null);

  const tts = useSpeechSynthesis();
  const handleVoiceTranscript = useCallback((text: string) => {
    setSearchQuery(text);
  }, []);
  const mic = useSpeechInput(handleVoiceTranscript);

  const loadSchemes = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchSchemes({
        language,
        level,
        category,
        q: searchQuery,
      });
      setSchemes(data.schemes);
      setCategories(data.available_categories);
      setDisclaimer(data.disclaimer);
      if (selected) {
        const refreshed = data.schemes.find((s) => s.scheme_id === selected.scheme_id);
        if (refreshed) setSelected(refreshed);
      }
    } catch (err) {
      const msg =
        err instanceof ApiClientError
          ? err.message
          : 'Unable to load official government schemes right now.';
      setError(msg);
      setSchemes([]);
    } finally {
      setLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [language, level, category, searchQuery]);

  useEffect(() => {
    void loadSchemes();
  }, [loadSchemes]);

  const handleCloseModal = () => {
    tts.stop();
    setSelected(null);
  };

  return (
    <section className="mod-page">
      <div className="container">
        <div className="mod-header">
          <div className="mod-title-row">
            <span className="mod-icon-badge" aria-hidden="true">
              <Landmark size={24} />
            </span>
            <div>
              <h1 className="mod-title">{copy.title}</h1>
              <p className="mod-subtitle">{copy.subtitle}</p>
            </div>
          </div>

          <div className="mod-lang-pills" role="group" aria-label="Schemes language selector">
            {(
              [
                ['en', 'English'],
                ['hi', 'हिंदी'],
                ['te', 'తెలుగు'],
              ] as const
            ).map(([code, label]) => (
              <button
                key={code}
                type="button"
                className={`mod-lang-pill ${language === code ? 'active' : ''}`}
                onClick={() => {
                  tts.stop();
                  setLanguage(code);
                }}
              >
                {label}
              </button>
            ))}
          </div>
        </div>

        <div className="mod-filter-bar">
          <div className="mod-search-row">
            <div className="mod-search-input-wrap">
              <Search size={17} className="mod-search-icon" aria-hidden="true" />
              <input
                type="search"
                className="mod-input with-icon"
                placeholder={copy.searchPlaceholder}
                aria-label="Search government schemes"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
              />
            </div>

            <button
              type="button"
              className="btn btn-secondary mod-btn-sm"
              title={copy.voiceSearch}
              onClick={() => (mic.listening ? mic.stopListening() : mic.startListening(language))}
            >
              {mic.listening ? <MicOff size={15} /> : <Mic size={15} />}
              {copy.voiceSearch}
            </button>

            <button
              type="button"
              className="btn btn-secondary mod-btn-sm"
              onClick={() => {
                setSearchQuery('');
                setLevel('all');
                setCategory('all');
              }}
            >
              <RefreshCw size={14} />
              {language === 'hi' ? 'रीसेट' : language === 'te' ? 'రీసెట్' : 'Reset'}
            </button>
          </div>

          {mic.micNotice && <div className="mod-meta-line" style={{ marginTop: '0.45rem' }}>{mic.micNotice}</div>}

          <div className="mod-filter-chips">
            <button
              type="button"
              className={`mod-chip ${level === 'all' ? 'active' : ''}`}
              onClick={() => setLevel('all')}
            >
              {copy.allLevels}
            </button>
            <button
              type="button"
              className={`mod-chip ${level === 'central' ? 'active' : ''}`}
              onClick={() => setLevel('central')}
            >
              {copy.centralLabel}
            </button>
            <button
              type="button"
              className={`mod-chip ${level === 'telangana' ? 'active' : ''}`}
              onClick={() => setLevel('telangana')}
            >
              {copy.telanganaLabel}
            </button>

            <span style={{ width: 1, height: 20, background: 'var(--border-subtle)', margin: '0 0.25rem' }} />

            <select
              className="mod-select"
              style={{ width: 'auto', minWidth: 190, padding: '0.35rem 0.65rem', fontSize: '0.82rem' }}
              aria-label="Filter by category"
              value={category}
              onChange={(e) => setCategory(e.target.value)}
            >
              <option value="all">{copy.allCategories}</option>
              {categories.map((cat) => (
                <option key={cat} value={cat}>
                  {labelCategory(cat, language)}
                </option>
              ))}
            </select>

            <span className="mod-meta-line" style={{ marginLeft: 'auto' }}>
              {schemes.length} {copy.countSuffix}
            </span>
          </div>
        </div>

        {language !== 'en' && (
          <div className="mod-banner mod-banner-info">
            <ShieldCheck size={18} style={{ flexShrink: 0, marginTop: 2 }} />
            <div>
              {language === 'hi'
                ? 'आधिकारिक योजना नाम अंग्रेज़ी में रखे गए हैं। हिंदी सारांश सुविधा के लिए दिया गया है; कानूनी पुष्टि के लिए आधिकारिक .gov.in पोर्टल देखें।'
                : 'అధికారిక పథకం పేర్లు ఆంగ్లంలో ఉంచబడ్డాయి. తెలుగు సారాంశం రైతుల సౌకర్యం కోసం అందించబడింది; చివరి నిర్ధారణ కోసం అధికారిక .gov.in పోర్టల్ చూడండి.'}
            </div>
          </div>
        )}

        {error && (
          <div className="mod-banner mod-banner-danger" role="alert">
            <AlertCircle size={18} style={{ flexShrink: 0, marginTop: 2 }} />
            <div>{error}</div>
          </div>
        )}

        {loading ? (
          <div className="mod-empty">{copy.loading}</div>
        ) : schemes.length === 0 ? (
          <div className="mod-empty">{copy.noResults}</div>
        ) : (
          <div className="mod-grid-3">
            {schemes.map((scheme) => (
              <article key={scheme.scheme_id} className="mod-card">
                <div className="mod-card-top">
                  <span
                    className={`mod-badge ${
                      scheme.government_level === 'telangana'
                        ? 'mod-badge-telangana'
                        : 'mod-badge-central'
                    }`}
                  >
                    {scheme.government_level === 'telangana'
                      ? copy.telanganaLabel
                      : copy.centralLabel}
                  </span>
                  <span className="mod-badge mod-badge-cat">{labelCategory(scheme.category, language)}</span>
                </div>

                <h3>{scheme.official_name}</h3>
                <p>{scheme.short_description}</p>

                <div className="mod-benefit-box">
                  <strong>{copy.benefitHeading}</strong>
                  {scheme.main_benefit}
                </div>

                <div className="mod-meta-line">
                  {copy.verifiedLabel}: {scheme.last_verified_date} · {scheme.source_name}
                </div>

                <div className="mod-card-footer">
                  <button
                    type="button"
                    className="btn btn-primary mod-btn-sm"
                    onClick={() => setSelected(scheme)}
                  >
                    {copy.viewDetails}
                  </button>
                  <button
                    type="button"
                    className="btn btn-secondary mod-btn-sm"
                    onClick={() => tts.speak(buildSpeechSummary(scheme, language), language)}
                  >
                    <Volume2 size={14} />
                    {copy.listen}
                  </button>
                  <a
                    href={scheme.official_url}
                    target="_blank"
                    rel="noreferrer"
                    className="mod-meta-line"
                    style={{ marginLeft: 'auto', display: 'inline-flex', alignItems: 'center', gap: 4, fontWeight: 600, color: 'var(--green-primary)' }}
                  >
                    {copy.officialPortal}
                    <ExternalLink size={12} />
                  </a>
                </div>
              </article>
            ))}
          </div>
        )}

        {tts.speaking && !selected && (
          <div className="mod-banner mod-banner-ok" style={{ marginTop: '1rem', alignItems: 'center' }}>
            <Volume2 size={17} />
            <div className="mod-tts-bar">
              <button type="button" className="btn btn-secondary mod-btn-sm" onClick={tts.togglePause}>
                {tts.paused ? <Play size={13} /> : <Pause size={13} />}
                {tts.paused ? copy.resume : copy.pause}
              </button>
              <button type="button" className="btn btn-secondary mod-btn-sm" onClick={tts.stop}>
                <Square size={13} />
                {copy.stop}
              </button>
            </div>
          </div>
        )}

        {tts.notice && (
          <div className="mod-meta-line" style={{ marginTop: '0.6rem' }}>
            {tts.notice}
          </div>
        )}

        {disclaimer && (
          <p className="mod-disclaimer">
            {language === 'hi'
              ? 'योजना पात्रता, लाभ राशि, दस्तावेज़ और आवेदन तिथियां समय-समय पर सरकारी अधिसूचना से बदल सकती हैं। कृपया आधिकारिक .gov.in पोर्टल या स्थानीय कृषि अधिकारी से अंतिम पुष्टि करें।'
              : language === 'te'
                ? 'పథకాల అర్హత, సహాయ మొత్తం, పత్రాలు మరియు దరఖాస్తు గడువులు ప్రభుత్వ ప్రకటనలను బట్టి మారవచ్చు. చివరి నిర్ధారణ కోసం అధికారిక .gov.in పోర్టల్ లేదా స్థానిక వ్యవసాయ అధికారిని సంప్రదించండి.'
                : disclaimer}
          </p>
        )}
      </div>

      {selected && (
        <div
          className="mod-modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-label={selected.official_name}
          onClick={(e) => {
            if (e.target === e.currentTarget) handleCloseModal();
          }}
        >
          <div className="mod-modal">
            <div className="mod-modal-head">
              <div>
                <div style={{ display: 'flex', gap: '0.45rem', flexWrap: 'wrap', marginBottom: '0.45rem' }}>
                  <span
                    className={`mod-badge ${
                      selected.government_level === 'telangana'
                        ? 'mod-badge-telangana'
                        : 'mod-badge-central'
                    }`}
                  >
                    {selected.government_level === 'telangana'
                      ? copy.telanganaLabel
                      : copy.centralLabel}
                  </span>
                  <span className="mod-badge mod-badge-cat">{labelCategory(selected.category, language)}</span>
                  <span className="mod-badge mod-badge-verified">
                    <ShieldCheck size={12} />
                    {selected.verification_status.replace(/_/g, ' ')}
                  </span>
                </div>
                <h2 style={{ margin: 0, color: 'var(--green-dark)', fontSize: '1.35rem' }}>
                  {selected.official_name}
                </h2>
              </div>
              <button
                type="button"
                className="btn btn-secondary mod-btn-sm"
                aria-label="Close details"
                onClick={handleCloseModal}
              >
                <X size={16} />
              </button>
            </div>

            <div className="mod-tts-bar" style={{ marginBottom: '0.85rem' }}>
              <button
                type="button"
                className="btn btn-primary mod-btn-sm"
                onClick={() => tts.speak(buildSpeechSummary(selected, language), language)}
              >
                <Volume2 size={14} />
                {copy.listen}
              </button>
              {tts.speaking && (
                <>
                  <button type="button" className="btn btn-secondary mod-btn-sm" onClick={tts.togglePause}>
                    {tts.paused ? <Play size={13} /> : <Pause size={13} />}
                    {tts.paused ? copy.resume : copy.pause}
                  </button>
                  <button type="button" className="btn btn-secondary mod-btn-sm" onClick={tts.stop}>
                    <Square size={13} />
                    {copy.stop}
                  </button>
                </>
              )}
            </div>

            <div className="mod-benefit-box">
              <strong>{copy.benefitHeading}</strong>
              {selected.main_benefit}
            </div>

            <div className="mod-modal-section">
              <h4>{copy.about}</h4>
              <p style={{ margin: 0, fontSize: '0.9rem', color: 'var(--text-secondary)' }}>
                {selected.short_description}
              </p>
              <p className="mod-meta-line" style={{ marginTop: '0.45rem' }}>
                {selected.translation_note}
              </p>
            </div>

            <div className="mod-modal-section">
              <h4>{copy.eligibility}</h4>
              <ul>
                {selected.eligibility.map((item, idx) => (
                  <li key={idx}>{item}</li>
                ))}
              </ul>
            </div>

            <div className="mod-modal-section">
              <h4>{copy.documents}</h4>
              <ul>
                {selected.required_documents.map((doc, idx) => (
                  <li key={idx}>{doc}</li>
                ))}
              </ul>
            </div>

            <div className="mod-modal-section">
              <h4>{copy.steps}</h4>
              <ol>
                {selected.application_steps.map((step, idx) => (
                  <li key={idx}>{step}</li>
                ))}
              </ol>
            </div>

            <div className="mod-modal-section">
              <h4>{copy.sourceInfo}</h4>
              <p className="mod-meta-line" style={{ margin: '0 0 0.3rem' }}>
                <strong>{copy.statusLabel}:</strong> {selected.current_status}
              </p>
              <p className="mod-meta-line" style={{ margin: '0 0 0.3rem' }}>
                <strong>{copy.deadlineLabel}:</strong>{' '}
                {selected.application_deadline || copy.deadlineNone}
              </p>
              <p className="mod-meta-line" style={{ margin: '0 0 0.6rem' }}>
                <strong>{copy.verifiedLabel}:</strong> {selected.last_verified_date} ·{' '}
                {selected.source_name}
              </p>
              <div style={{ display: 'flex', gap: '0.6rem', flexWrap: 'wrap' }}>
                <a
                  href={selected.official_url}
                  target="_blank"
                  rel="noreferrer"
                  className="btn btn-primary mod-btn-sm"
                >
                  {copy.officialPortal}
                  <ExternalLink size={14} />
                </a>
                {selected.source_url !== selected.official_url && (
                  <a
                    href={selected.source_url}
                    target="_blank"
                    rel="noreferrer"
                    className="btn btn-secondary mod-btn-sm"
                  >
                    {language === 'hi' ? 'स्रोत संदर्भ' : language === 'te' ? 'మూల సూచన' : 'Source Reference'}
                    <ExternalLink size={14} />
                  </a>
                )}
              </div>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
