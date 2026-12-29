import { useCallback, useEffect, useMemo, useRef, useState, type DragEvent } from 'react';
import {
  AlertCircle,
  ArrowRight,
  BookOpen,
  Camera,
  ExternalLink,
  FolderOpen,
  Globe,
  Loader2,
  Mic,
  Pause,
  Play,
  RefreshCw,
  ScanSearch,
  Sparkles,
  Sprout,
  Square,
  Trash2,
  UploadCloud,
  Volume2,
} from 'lucide-react';
import { useLocation, useNavigate } from 'react-router-dom';
import farmerBanner from '../assets/detect-farmer-banner.jpg';
import {
  DetectTomatoIcon,
  ExampleLeafIllustration,
  TomatoBranchIllustration,
  VoiceBotAvatar,
  WaveformBars,
} from '../components/DetectIllustrations';
import { FarmerAdvisoryView } from '../components/FarmerAdvisoryView';
import { useLanguage } from '../context/LanguageContext';
import { useSpeechSynthesis } from '../hooks/useSpeechAssistant';
import { ApiClientError, analyzeAndAdvise } from '../services/apiClient';
import type { AdvisoryResponseData, LanguageCode } from '../types/api';
import '../styles/detect.css';

const ALLOWED_EXTENSIONS = new Set(['.jpg', '.jpeg', '.png', '.webp', '.bmp']);
const ALLOWED_MIME = new Set([
  'image/jpeg',
  'image/jpg',
  'image/png',
  'image/webp',
  'image/bmp',
]);
const MAX_BYTES = 10 * 1024 * 1024;

const LANG_OPTIONS: Array<{ code: LanguageCode; label: string }> = [
  { code: 'en', label: 'English' },
  { code: 'hi', label: 'हिंदी' },
  { code: 'te', label: 'తెలుగు' },
];

interface DetectCopy {
  sidebarHeading: string;
  sidebarDesc: string;
  feat1Title: string;
  feat1Desc: string;
  feat2Title: string;
  feat2Desc: string;
  feat3Title: string;
  feat3Desc: string;
  feat4Title: string;
  feat4Desc: string;
  pageTitle: string;
  pageSubtitle: string;
  voiceTitle: string;
  voiceSub: string;
  step1Title: string;
  step1Desc: string;
  step2Title: string;
  step2Desc: string;
  step3Title: string;
  step3Desc: string;
  uploadTitle: string;
  uploadSub: string;
  chooseImage: string;
  formatsPill: string;
  changeImage: string;
  removeImage: string;
  exampleLabelLine1: string;
  exampleLabelLine2: string;
  exHealthy: string;
  exEarlyBlight: string;
  exBacterialSpot: string;
  exMosaicVirus: string;
  examplesNote: string;
  analyzeBtn: string;
  analyzingBtn: string;
  listenAdvisory: string;
  play: string;
  pause: string;
  resume: string;
  stop: string;
}

const DETECT_COPY: Record<LanguageCode, DetectCopy> = {
  en: {
    sidebarHeading: 'Detect Tomato Disease',
    sidebarDesc:
      'Upload a tomato leaf image and get AI-based disease identification, causes, precautions and safe management advice.',
    feat1Title: 'AI Disease Detection',
    feat1Desc: 'Identify tomato leaf diseases from an image.',
    feat2Title: 'Evidence-Backed Advice',
    feat2Desc: 'Guidance from trusted agricultural sources.',
    feat3Title: 'Multilingual Support',
    feat3Desc: 'English · Hindi · Telugu.',
    feat4Title: 'Voice Assistant',
    feat4Desc: 'Listen to results in your preferred language.',
    pageTitle: 'Detect Tomato Disease',
    pageSubtitle: 'Upload a clear tomato leaf photo and get instant, evidence-based advisory.',
    voiceTitle: 'KisanAI Voice Assistant',
    voiceSub: 'Ask your question or listen to the results in your language.',
    step1Title: 'Take a Clear Photo',
    step1Desc: 'Capture a close-up photo of a tomato leaf.',
    step2Title: 'Upload the Image',
    step2Desc: 'Select or drag & drop the leaf image.',
    step3Title: 'Get Advisory',
    step3Desc: 'Know the disease, symptoms, causes and safe management.',
    uploadTitle: 'Upload Tomato Leaf Image',
    uploadSub: 'Drag & drop an image here or click to browse',
    chooseImage: 'Choose Image',
    formatsPill: 'Supports JPG, JPEG, PNG, WEBP and BMP (up to 10 MB)',
    changeImage: 'Change Image',
    removeImage: 'Remove',
    exampleLabelLine1: 'Example',
    exampleLabelLine2: 'Tomato Leaves:',
    exHealthy: 'Healthy',
    exEarlyBlight: 'Early Blight',
    exBacterialSpot: 'Bacterial Spot',
    exMosaicVirus: 'Mosaic Virus',
    examplesNote:
      'Illustrative examples only — they do not trigger predictions. Upload your own clear tomato leaf photo above.',
    analyzeBtn: 'Analyze & Predict Disease',
    analyzingBtn: 'Analyzing...',
    listenAdvisory: 'Listen to Advisory',
    play: 'Play',
    pause: 'Pause',
    resume: 'Resume',
    stop: 'Stop',
  },
  hi: {
    sidebarHeading: 'टमाटर रोग पहचान',
    sidebarDesc:
      'टमाटर के पत्ते की फोटो अपलोड करें और AI-आधारित रोग पहचान, कारण, सावधानियां और सुरक्षित प्रबंधन सलाह पाएं।',
    feat1Title: 'AI रोग पहचान',
    feat1Desc: 'फोटो से टमाटर के पत्तों के रोग पहचानें।',
    feat2Title: 'साक्ष्य-आधारित सलाह',
    feat2Desc: 'विश्वसनीय कृषि स्रोतों से मार्गदर्शन।',
    feat3Title: 'बहुभाषी सहायता',
    feat3Desc: 'अंग्रेज़ी · हिंदी · तेलुगु।',
    feat4Title: 'आवाज़ सहायक',
    feat4Desc: 'अपनी पसंदीदा भाषा में परिणाम सुनें।',
    pageTitle: 'टमाटर रोग पहचान',
    pageSubtitle: 'टमाटर के पत्ते की साफ़ फोटो अपलोड करें और तुरंत साक्ष्य-आधारित सलाह पाएं।',
    voiceTitle: 'KisanAI आवाज़ सहायक',
    voiceSub: 'अपना प्रश्न पूछें या अपनी भाषा में परिणाम सुनें।',
    step1Title: 'साफ़ फोटो लें',
    step1Desc: 'टमाटर के पत्ते की नज़दीकी और साफ़ फोटो लें।',
    step2Title: 'इमेज अपलोड करें',
    step2Desc: 'पत्ते की फोटो चुनें या खींचकर छोड़ें।',
    step3Title: 'सलाह पाएं',
    step3Desc: 'रोग, लक्षण, कारण और सुरक्षित प्रबंधन जानें।',
    uploadTitle: 'टमाटर के पत्ते की इमेज अपलोड करें',
    uploadSub: 'यहाँ फोटो खींचकर छोड़ें या ब्राउज़ करने के लिए क्लिक करें',
    chooseImage: 'इमेज चुनें',
    formatsPill: 'JPG, JPEG, PNG, WEBP और BMP समर्थित (अधिकतम 10 MB)',
    changeImage: 'इमेज बदलें',
    removeImage: 'हटाएं',
    exampleLabelLine1: 'उदाहरण',
    exampleLabelLine2: 'टमाटर के पत्ते:',
    exHealthy: 'स्वस्थ',
    exEarlyBlight: 'अर्ली ब्लाइट',
    exBacterialSpot: 'बैक्टीरियल स्पॉट',
    exMosaicVirus: 'मोज़ेक वायरस',
    examplesNote:
      'ये केवल उदाहरण चित्र हैं — इनसे जांच शुरू नहीं होती। ऊपर अपने टमाटर के पत्ते की साफ़ फोटो अपलोड करें।',
    analyzeBtn: 'जांच करें और रोग पहचानें',
    analyzingBtn: 'जांच हो रही है...',
    listenAdvisory: 'सलाह सुनें',
    play: 'चलाएं',
    pause: 'रोकें',
    resume: 'जारी रखें',
    stop: 'बंद करें',
  },
  te: {
    sidebarHeading: 'టమాటా వ్యాధి గుర్తింపు',
    sidebarDesc:
      'టమాటా ఆకు ఫోటోను అప్‌లోడ్ చేసి AI ఆధారిత వ్యాధి గుర్తింపు, కారణాలు, జాగ్రత్తలు మరియు సురక్షిత యాజమాన్య సలహాలు పొందండి.',
    feat1Title: 'AI వ్యాధి గుర్తింపు',
    feat1Desc: 'ఫోటో నుండి టమాటా ఆకు వ్యాధులను గుర్తించండి.',
    feat2Title: 'ఆధారాలతో కూడిన సలహా',
    feat2Desc: 'నమ్మకమైన వ్యవసాయ మూలాల నుండి మార్గదర్శకత్వం.',
    feat3Title: 'బహుభాషా మద్దతు',
    feat3Desc: 'ఇంగ్లీష్ · హిందీ · తెలుగు.',
    feat4Title: 'వాయిస్ సహాయకుడు',
    feat4Desc: 'మీకు నచ్చిన భాషలో ఫలితాలను వినండి.',
    pageTitle: 'టమాటా వ్యాధి గుర్తింపు',
    pageSubtitle: 'స్పష్టమైన టమాటా ఆకు ఫోటోను అప్‌లోడ్ చేసి తక్షణ ఆధారాలతో కూడిన సలహా పొందండి.',
    voiceTitle: 'KisanAI వాయిస్ సహాయకుడు',
    voiceSub: 'మీ ప్రశ్న అడగండి లేదా మీ భాషలో ఫలితాలను వినండి.',
    step1Title: 'స్పష్టమైన ఫోటో తీయండి',
    step1Desc: 'టమాటా ఆకును దగ్గరగా మరియు స్పష్టంగా ఫోటో తీయండి.',
    step2Title: 'ఇమేజ్ అప్‌లోడ్ చేయండి',
    step2Desc: 'ఆకు ఫోటోను ఎంచుకోండి లేదా లాగి వదలండి.',
    step3Title: 'సలహా పొందండి',
    step3Desc: 'వ్యాధి, లక్షణాలు, కారణాలు మరియు సురక్షిత యాజమాన్యం తెలుసుకోండి.',
    uploadTitle: 'టమాటా ఆకు ఇమేజ్ అప్‌లోడ్ చేయండి',
    uploadSub: 'ఫోటోను ఇక్కడ లాగి వదలండి లేదా బ్రౌజ్ చేయడానికి క్లిక్ చేయండి',
    chooseImage: 'ఇమేజ్ ఎంచుకోండి',
    formatsPill: 'JPG, JPEG, PNG, WEBP మరియు BMP మద్దతు (గరిష్టంగా 10 MB)',
    changeImage: 'ఇమేజ్ మార్చండి',
    removeImage: 'తొలగించండి',
    exampleLabelLine1: 'ఉదాహరణ',
    exampleLabelLine2: 'టమాటా ఆకులు:',
    exHealthy: 'ఆరోగ్యకరమైనది',
    exEarlyBlight: 'ఎర్లీ బ్లైట్',
    exBacterialSpot: 'బాక్టీరియల్ స్పాట్',
    exMosaicVirus: 'మొజాయిక్ వైరస్',
    examplesNote:
      'ఇవి ఉదాహరణ చిత్రాలు మాత్రమే — ఇవి పరీక్షను ప్రారంభించవు. పైన మీ స్వంత స్పష్టమైన టమాటా ఆకు ఫోటోను అప్‌లోడ్ చేయండి.',
    analyzeBtn: 'విశ్లేషించి వ్యాధిని గుర్తించండి',
    analyzingBtn: 'విశ్లేషిస్తోంది...',
    listenAdvisory: 'సలహా వినండి',
    play: 'ప్లే',
    pause: 'పాజ్',
    resume: 'కొనసాగించు',
    stop: 'ఆపు',
  },
};

interface DetectLocationState {
  initialFile?: File;
  autoAnalyze?: boolean;
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function DetectPage() {
  const { language, setLanguage, t } = useLanguage();
  const copy = DETECT_COPY[language];
  const location = useLocation();
  const navigate = useNavigate();
  const state = (location.state as DetectLocationState | null) || null;
  const inputRef = useRef<HTMLInputElement>(null);
  const resultsRef = useRef<HTMLDivElement>(null);
  const didAutoRun = useRef(false);

  const [file, setFile] = useState<File | null>(state?.initialFile || null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [validationError, setValidationError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [result, setResult] = useState<AdvisoryResponseData | null>(null);

  const tts = useSpeechSynthesis();

  useEffect(() => {
    if (!file) {
      setPreviewUrl(null);
      return;
    }
    const url = URL.createObjectURL(file);
    setPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  const validateAndSelect = (selected: File | null) => {
    tts.stop();
    setValidationError(null);
    setErrorMsg(null);
    setResult(null);
    if (!selected) {
      setFile(null);
      return;
    }
    const extIdx = selected.name.lastIndexOf('.');
    const ext = extIdx >= 0 ? selected.name.slice(extIdx).toLowerCase() : '';
    const mimeOk = !selected.type || ALLOWED_MIME.has(selected.type.toLowerCase());
    const extOk = !ext || ALLOWED_EXTENSIONS.has(ext);
    if (!mimeOk || !extOk || (!selected.type && !ext)) {
      setValidationError(t.uploadInvalidType);
      return;
    }
    if (selected.size > MAX_BYTES) {
      setValidationError(t.uploadTooLarge);
      return;
    }
    setFile(selected);
  };

  const runAnalysis = useCallback(
    async (targetFile: File) => {
      tts.stop();
      setLoading(true);
      setErrorMsg(null);
      setResult(null);
      try {
        const data = await analyzeAndAdvise(targetFile, language, '');
        setResult(data);
        setTimeout(() => {
          if (typeof resultsRef.current?.scrollIntoView === 'function') {
            resultsRef.current.scrollIntoView({ behavior: 'smooth', block: 'start' });
          }
        }, 120);
      } catch (err) {
        if (err instanceof ApiClientError) {
          if (err.kind === 'timeout') setErrorMsg(t.errorTimeout);
          else if (err.kind === 'network') setErrorMsg(t.errorNetwork);
          else setErrorMsg(err.message);
        } else {
          setErrorMsg(t.errorGenericTitle);
        }
      } finally {
        setLoading(false);
      }
    },
    [language, t.errorGenericTitle, t.errorNetwork, t.errorTimeout, tts],
  );

  useEffect(() => {
    if (state?.initialFile && state.autoAnalyze && !didAutoRun.current) {
      didAutoRun.current = true;
      void runAnalysis(state.initialFile);
    }
  }, [runAnalysis, state]);

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setIsDragging(false);
    if (loading) return;
    validateAndSelect(e.dataTransfer.files?.[0] || null);
  };

  const openPicker = () => {
    if (!loading) inputRef.current?.click();
  };

  const speechText = useMemo(() => {
    if (!result) return '';
    const pred = result.disease_prediction?.prediction;
    const ea = result.evidence_advisory;
    const parts: string[] = [];
    if (pred) {
      parts.push(
        pred.class_index === 9
          ? t.healthyHeadline
          : `Predicted disease: ${pred.disease_name}. Uncalibrated model score: ${(pred.confidence * 100).toFixed(1)} percent.`,
      );
    }
    if (ea?.identification_summary) parts.push(ea.identification_summary);
    if (ea?.symptoms.length) parts.push(`Symptoms: ${ea.symptoms.join('. ')}`);
    if (ea?.causes.length) parts.push(`Causes: ${ea.causes.join('. ')}`);
    if (ea?.spread_and_survival.length) parts.push(`Spread: ${ea.spread_and_survival.join('. ')}`);
    if (ea?.precautions.length) parts.push(`Precautions: ${ea.precautions.join('. ')}`);
    if (ea?.safe_management.length) parts.push(`Safe management: ${ea.safe_management.join('. ')}`);
    return parts.join(' ');
  }, [result, t.healthyHeadline]);

  return (
    <div className="detect-shell">
      {/* COMPLETE LEFT SIDEBAR */}
      <aside className="detect-sidebar" aria-label="About KisanAI Disease Detection">
        <img
          src={farmerBanner}
          alt="Smiling Indian farmer inspecting a tomato leaf on a smartphone in a tomato field"
          className="detect-sidebar-photo"
        />

        <div className="detect-sidebar-banner">
          <h2>{copy.sidebarHeading}</h2>
          <p>{copy.sidebarDesc}</p>
        </div>

        <div className="detect-feature-list">
          <div className="detect-feature-item">
            <span className="detect-feature-icon" aria-hidden="true">
              <ScanSearch size={18} />
            </span>
            <div className="detect-feature-text">
              <h3>{copy.feat1Title}</h3>
              <p>{copy.feat1Desc}</p>
            </div>
          </div>

          <div className="detect-feature-item">
            <span className="detect-feature-icon" aria-hidden="true">
              <BookOpen size={18} />
            </span>
            <div className="detect-feature-text">
              <h3>{copy.feat2Title}</h3>
              <p>{copy.feat2Desc}</p>
            </div>
          </div>

          <div className="detect-feature-item">
            <span className="detect-feature-icon" aria-hidden="true">
              <Globe size={18} />
            </span>
            <div className="detect-feature-text">
              <h3>{copy.feat3Title}</h3>
              <p>{copy.feat3Desc}</p>
            </div>
          </div>

          <div className="detect-feature-item">
            <span className="detect-feature-icon" aria-hidden="true">
              <Mic size={18} />
            </span>
            <div className="detect-feature-text">
              <h3>{copy.feat4Title}</h3>
              <p>{copy.feat4Desc}</p>
            </div>
          </div>
        </div>
      </aside>

      {/* MAIN CONTENT */}
      <div className="detect-main">
        {/* Top Heading + KisanAI Voice Assistant */}
        <header className="detect-topbar">
          <div className="detect-heading-group">
            <DetectTomatoIcon />
            <div>
              <h1>{copy.pageTitle}</h1>
              <p>{copy.pageSubtitle}</p>
            </div>
          </div>

          <div className="voice-top-pill" role="region" aria-label="KisanAI Voice Assistant">
            <VoiceBotAvatar size={36} />
            <div>
              <div className="voice-top-title">
                {copy.voiceTitle}
                <WaveformBars active={tts.speaking && !tts.paused} />
              </div>
              <div className="voice-top-sub">{copy.voiceSub}</div>
            </div>
            <div className="voice-lang-pills" role="group" aria-label="Language selection">
              {LANG_OPTIONS.map((opt) => (
                <button
                  key={opt.code}
                  type="button"
                  className={`voice-lang-pill ${language === opt.code ? 'active' : ''}`}
                  onClick={() => setLanguage(opt.code)}
                  aria-pressed={language === opt.code}
                >
                  {opt.label}
                </button>
              ))}
            </div>
          </div>
        </header>

        {/* Three-Step Farmer Guide */}
        <section className="detect-steps-strip" aria-label="How to use Disease Detection">
          <div className="detect-step-card">
            <span className="detect-step-num">1</span>
            <Camera size={24} className="detect-step-icon" aria-hidden="true" />
            <div>
              <h3>{copy.step1Title}</h3>
              <p>{copy.step1Desc}</p>
            </div>
          </div>

          <ArrowRight size={20} className="detect-step-arrow" aria-hidden="true" />

          <div className="detect-step-card">
            <span className="detect-step-num">2</span>
            <UploadCloud size={24} className="detect-step-icon" aria-hidden="true" />
            <div>
              <h3>{copy.step2Title}</h3>
              <p>{copy.step2Desc}</p>
            </div>
          </div>

          <ArrowRight size={20} className="detect-step-arrow" aria-hidden="true" />

          <div className="detect-step-card">
            <span className="detect-step-num">3</span>
            <Sprout size={24} className="detect-step-icon" aria-hidden="true" />
            <div>
              <h3>{copy.step3Title}</h3>
              <p>{copy.step3Desc}</p>
            </div>
          </div>
        </section>

        {/* Hidden file input */}
        <input
          ref={inputRef}
          id="detect-leaf-image-input"
          type="file"
          accept=".jpg,.jpeg,.png,.webp,.bmp,image/jpeg,image/png,image/webp,image/bmp"
          style={{ display: 'none' }}
          disabled={loading}
          onChange={(e) => {
            validateAndSelect(e.target.files?.[0] || null);
            e.target.value = '';
          }}
        />

        {/* Large Spacious Upload Area */}
        <div
          className={`detect-drop-box ${isDragging ? 'dragging' : ''}`}
          onDragOver={(e) => {
            e.preventDefault();
            if (!loading) setIsDragging(true);
          }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={handleDrop}
        >
          {!file || !previewUrl ? (
            <div className="detect-drop-center">
              <UploadCloud size={44} color="#0f7c17" strokeWidth={1.9} aria-hidden="true" />
              <h2>{copy.uploadTitle}</h2>
              <p>{copy.uploadSub}</p>
              <button
                type="button"
                className="detect-choose-btn"
                disabled={loading}
                onClick={openPicker}
              >
                <FolderOpen size={18} aria-hidden="true" />
                {copy.chooseImage}
              </button>
              <div className="detect-formats-pill">{copy.formatsPill}</div>
            </div>
          ) : (
            <div className="detect-preview-wrap">
              <img
                src={previewUrl}
                alt="Selected tomato leaf preview"
                className="detect-preview-img"
              />
              <div style={{ fontSize: '0.84rem', fontWeight: 600, color: '#1b3e20' }}>
                {file.name} ({formatFileSize(file.size)})
              </div>
              <div className="detect-preview-actions">
                <button
                  type="button"
                  className="btn btn-secondary"
                  disabled={loading}
                  onClick={openPicker}
                >
                  <RefreshCw size={15} aria-hidden="true" />
                  {copy.changeImage}
                </button>
                <button
                  type="button"
                  className="btn btn-ghost-danger"
                  disabled={loading}
                  onClick={() => validateAndSelect(null)}
                >
                  <Trash2 size={15} aria-hidden="true" />
                  {copy.removeImage}
                </button>
              </div>
            </div>
          )}

          <TomatoBranchIllustration />
        </div>

        {validationError && (
          <div className="notice notice-danger" role="alert" style={{ marginTop: '0.8rem' }}>
            <AlertCircle size={18} style={{ flexShrink: 0, marginTop: 2 }} aria-hidden="true" />
            <span>{validationError}</span>
          </div>
        )}

        {/* Example Tomato Leaves (Illustrative only — do not trigger predictions) */}
        <div className="detect-examples-row" aria-label="Example tomato leaf illustrations">
          <div className="detect-examples-label">
            {copy.exampleLabelLine1}
            <br />
            {copy.exampleLabelLine2}
          </div>

          <div className="detect-example-card">
            <div className="detect-example-frame">
              <ExampleLeafIllustration variant="healthy" />
            </div>
            <span>{copy.exHealthy}</span>
          </div>

          <div className="detect-example-card">
            <div className="detect-example-frame">
              <ExampleLeafIllustration variant="early_blight" />
            </div>
            <span>{copy.exEarlyBlight}</span>
          </div>

          <div className="detect-example-card">
            <div className="detect-example-frame">
              <ExampleLeafIllustration variant="bacterial_spot" />
            </div>
            <span>{copy.exBacterialSpot}</span>
          </div>

          <div className="detect-example-card">
            <div className="detect-example-frame">
              <ExampleLeafIllustration variant="mosaic_virus" />
            </div>
            <span>{copy.exMosaicVirus}</span>
          </div>
        </div>
        <p className="detect-examples-note">{copy.examplesNote}</p>

        {/* Main Prominent Action Button */}
        <div className="detect-main-cta-wrap">
          <button
            type="button"
            className="detect-main-cta"
            disabled={!file || loading}
            onClick={() => file && void runAnalysis(file)}
          >
            {loading ? (
              <>
                <Loader2 size={20} className="spin" aria-hidden="true" />
                {copy.analyzingBtn}
              </>
            ) : (
              <>
                <Sparkles size={20} aria-hidden="true" />
                {copy.analyzeBtn}
                <ArrowRight size={20} aria-hidden="true" />
              </>
            )}
          </button>
        </div>

        {/* Error banner (shown only on failure) */}
        {errorMsg && (
          <div className="notice notice-danger" role="alert" style={{ marginTop: '1.25rem' }}>
            <AlertCircle size={19} style={{ flexShrink: 0, marginTop: 2 }} aria-hidden="true" />
            <div>
              <strong style={{ display: 'block', marginBottom: '0.15rem' }}>{t.errorGenericTitle}</strong>
              <span>{errorMsg}</span>
            </div>
          </div>
        )}

        {/* RESULTS SECTION — HIDDEN until real backend analysis completes! */}
        {result && (
          <div ref={resultsRef} className="detect-results-section">
            <div className="detect-results-topbar">
              <div className="detect-audio-controls">
                <Volume2 size={18} color="#0e6d12" aria-hidden="true" />
                <strong style={{ fontSize: '0.9rem', color: '#133d18' }}>{copy.listenAdvisory}</strong>
                {!tts.speaking ? (
                  <button
                    type="button"
                    className="detect-audio-btn"
                    onClick={() => tts.speak(speechText, language)}
                  >
                    <Play size={14} aria-hidden="true" />
                    {copy.play} ({language.toUpperCase()})
                  </button>
                ) : (
                  <>
                    <button
                      type="button"
                      className="detect-audio-btn"
                      onClick={tts.togglePause}
                    >
                      {tts.paused ? <Play size={14} aria-hidden="true" /> : <Pause size={14} aria-hidden="true" />}
                      {tts.paused ? copy.resume : copy.pause}
                    </button>
                    <button
                      type="button"
                      className="detect-audio-btn secondary"
                      onClick={tts.stop}
                    >
                      <Square size={12} aria-hidden="true" />
                      {copy.stop}
                    </button>
                  </>
                )}
              </div>

              <button
                type="button"
                className="btn btn-secondary"
                onClick={() =>
                  navigate('/results', {
                    state: {
                      mode: 'advise',
                      result,
                      fileName: file?.name,
                      file: file || undefined,
                    },
                  })
                }
              >
                <ExternalLink size={15} aria-hidden="true" />
                {t.detectViewResultsBtn}
              </button>
            </div>

            {tts.notice && (
              <p style={{ margin: 0, fontSize: '0.8rem', color: '#6b4c07' }} role="status">
                {tts.notice}
              </p>
            )}

            <FarmerAdvisoryView
              prediction={result.disease_prediction}
              overallStatus={result.status}
              advisory={result.advisory}
              evidenceAdvisory={result.evidence_advisory}
              retrieval={result.retrieval}
              citations={result.citations}
              safetyValidation={result.safety_validation}
              safetyNotice={result.safety_notice}
            />
          </div>
        )}
      </div>
    </div>
  );
}
