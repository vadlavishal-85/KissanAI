import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertCircle,
  ArrowUpDown,
  BarChart3,
  Clock,
  Info,
  Pause,
  Play,
  RefreshCw,
  Search,
  Square,
  TrendingUp,
  Volume2,
} from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import { useSarvamTranslation } from '../hooks/useSarvamTranslation';
import { useSpeechSynthesis } from '../hooks/useSpeechAssistant';
import {
  ApiClientError,
  fetchMarketCompare,
  fetchMarketFilters,
  fetchMarketHistory,
  fetchMarketPrices,
} from '../services/apiClient';
import type { LanguageCode } from '../types/api';
import type {
  MarketCompareData,
  MarketFiltersData,
  MarketHistoryData,
  MarketPricesData,
} from '../types/market';
import '../styles/modules.css';

const DEFAULT_STATES = [
  'Telangana',
  'Andhra Pradesh',
  'Maharashtra',
  'Karnataka',
  'Tamil Nadu',
  'Madhya Pradesh',
  'Gujarat',
  'Uttar Pradesh',
  'Rajasthan',
];

const DEFAULT_COMMODITIES = [
  'Tomato',
  'Onion',
  'Potato',
  'Green Chilli',
  'Dry Chillies',
  'Paddy(Common)',
  'Rice',
  'Cotton',
  'Maize',
  'Turmeric',
];

interface MarketCopy {
  title: string;
  subtitle: string;
  lastUpdated: string;
  reportingDateLabel: string;
  state: string;
  commodity: string;
  district: string;
  market: string;
  date: string;
  allDistricts: string;
  allMarkets: string;
  searchBtn: string;
  resetBtn: string;
  retryBtn: string;
  listenSummary: string;
  pause: string;
  resume: string;
  stop: string;
  minCard: string;
  maxCard: string;
  modalCard: string;
  unitLabel: string;
  notAvailable: string;
  tableHeading: string;
  recordsLabel: string;
  colCompare: string;
  colDistrict: string;
  colMarket: string;
  colCommodity: string;
  colVariety: string;
  colMin: string;
  colMax: string;
  colModal: string;
  colDate: string;
  prevBtn: string;
  nextBtn: string;
  pageLabel: string;
  compareHeading: string;
  clearSelection: string;
  compareEmpty: string;
  compareNote: string;
  historyHeading: string;
  days7: string;
  days30: string;
  historyUnavailableNote: string;
  guideHeading: string;
  minExplainTitle: string;
  minExplainText: string;
  maxExplainTitle: string;
  maxExplainText: string;
  modalExplainTitle: string;
  modalExplainText: string;
  sourceLabel: string;
  sourceValue: string;
  variationNote: string;
  arrivalQtyNote: string;
  loading: string;
  emptyRecords: string;
  keyMissingTitle: string;
  keyMissingDesc: string;
  invalidKeyTitle: string;
  invalidKeyDesc: string;
  rateLimitTitle: string;
  rateLimitDesc: string;
  apiUnavailableTitle: string;
  apiUnavailableDesc: string;
  cachedFallbackBadge: string;
  cachedFreshBadge: string;
  disclaimer: string;
}

const COPY: Record<LanguageCode, MarketCopy> = {
  en: {
    title: 'Tomato Market Prices',
    subtitle:
      'Check daily official mandi prices for Tomato and other crops from Government of India markets (AGMARKNET / data.gov.in).',
    lastUpdated: 'Last Updated',
    reportingDateLabel: 'Reporting Date',
    state: 'State',
    commodity: 'Commodity',
    district: 'District',
    market: 'Market / Mandi',
    date: 'Date',
    allDistricts: 'All Districts',
    allMarkets: 'All Markets',
    searchBtn: 'Search Prices',
    resetBtn: 'Reset',
    retryBtn: 'Retry',
    listenSummary: 'Listen Summary',
    pause: 'Pause',
    resume: 'Resume',
    stop: 'Stop',
    minCard: 'Minimum Price',
    maxCard: 'Maximum Price',
    modalCard: 'Modal Price (Median)',
    unitLabel: 'INR per Quintal (100 kg)',
    notAvailable: 'Not available',
    tableHeading: 'Market Comparison Table',
    recordsLabel: 'record(s)',
    colCompare: 'Compare',
    colDistrict: 'District',
    colMarket: 'Market',
    colCommodity: 'Commodity',
    colVariety: 'Variety',
    colMin: 'Min Price',
    colMax: 'Max Price',
    colModal: 'Modal Price',
    colDate: 'Reporting Date',
    prevBtn: 'Previous',
    nextBtn: 'Next',
    pageLabel: 'Page',
    compareHeading: 'Modal Price Comparison Across Markets',
    clearSelection: 'Clear Selection',
    compareEmpty: 'No official records are available to compare for these filters.',
    compareNote:
      'Prices shown are genuine AGMARKNET records. Actual farmer realization may differ after transport, grading, hamali, and commission.',
    historyHeading: 'Historical Price Trend',
    days7: '7 Days',
    days30: '30 Days',
    historyUnavailableNote:
      'The official AGMARKNET Current Daily Price feed publishes only the latest single reporting date, so a multi-day trend line is unavailable. No synthetic prices are shown.',
    guideHeading: 'Understanding Mandi Prices',
    minExplainTitle: 'Minimum Price',
    minExplainText: 'The lowest reported trade price for the crop in that market on that date (often smaller or lower-grade produce).',
    maxExplainTitle: 'Maximum Price',
    maxExplainText: 'The highest reported trade price in that market (often top-grade, fresh, uniform lots).',
    modalExplainTitle: 'Modal Price',
    modalExplainText: 'The most common trading price at which the largest quantity was sold on that day — best reference for farmers.',
    sourceLabel: 'Data Source',
    sourceValue: 'Government of India — data.gov.in (AGMARKNET)',
    variationNote: 'Mandi prices vary by market, crop variety, quality grade, moisture, and reporting date.',
    arrivalQtyNote: 'Arrival quantity is not published in this daily data.gov.in resource schema.',
    loading: 'Fetching live mandi prices from Government of India (data.gov.in)...',
    emptyRecords: 'No genuine mandi records were reported for the selected filters. Try choosing All Districts/Markets or another date.',
    keyMissingTitle: 'data.gov.in API Key Missing',
    keyMissingDesc: 'Configure DATA_GOV_API_KEY in backend/.env and restart FastAPI to load live mandi prices. No sample prices are shown.',
    invalidKeyTitle: 'Invalid or Unauthorized API Key',
    invalidKeyDesc: 'data.gov.in rejected DATA_GOV_API_KEY (HTTP 401/403). Please verify your key in backend/.env.',
    rateLimitTitle: 'API Rate Limit Reached',
    rateLimitDesc: 'data.gov.in temporarily rate-limited requests (HTTP 429). Please wait a moment and click Retry.',
    apiUnavailableTitle: 'Market Price API Unavailable',
    apiUnavailableDesc: 'Could not reach Government of India data.gov.in service right now. Please click Retry.',
    cachedFallbackBadge: 'Showing cached official records due to temporary upstream issue.',
    cachedFreshBadge: 'Served from recent short-term server cache to avoid unnecessary API calls.',
    disclaimer:
      'All displayed figures come strictly from Government of India data.gov.in (Resource 9ef84268-d588-465a-a308-a864a43d0070). No fictional or estimated prices are ever generated.',
  },
  hi: {
    title: 'टमाटर मंडी भाव',
    subtitle:
      'भारत सरकार की मंडियों (AGMARKNET / data.gov.in) से टमाटर और अन्य फसलों के दैनिक आधिकारिक भाव देखें।',
    lastUpdated: 'अंतिम अपडेट',
    reportingDateLabel: 'रिपोर्टिंग तिथि',
    state: 'राज्य',
    commodity: 'फसल / वस्तु',
    district: 'जिला',
    market: 'मंडी / बाजार',
    date: 'तिथि',
    allDistricts: 'सभी जिले',
    allMarkets: 'सभी मंडियां',
    searchBtn: 'भाव देखें',
    resetBtn: 'रीसेट',
    retryBtn: 'पुनः प्रयास करें',
    listenSummary: 'सारांश सुनें',
    pause: 'रोकें',
    resume: 'जारी रखें',
    stop: 'बंद करें',
    minCard: 'न्यूनतम भाव',
    maxCard: 'अधिकतम भाव',
    modalCard: 'मॉडल भाव (माध्यिका)',
    unitLabel: 'रुपये प्रति क्विंटल (100 किग्रा)',
    notAvailable: 'उपलब्ध नहीं',
    tableHeading: 'मंडी तुलना तालिका',
    recordsLabel: 'रिकॉर्ड',
    colCompare: 'तुलना',
    colDistrict: 'जिला',
    colMarket: 'मंडी',
    colCommodity: 'फसल',
    colVariety: 'किस्म',
    colMin: 'न्यूनतम भाव',
    colMax: 'अधिकतम भाव',
    colModal: 'मॉडल भाव',
    colDate: 'रिपोर्टिंग तिथि',
    prevBtn: 'पिछला',
    nextBtn: 'अगला',
    pageLabel: 'पृष्ठ',
    compareHeading: 'विभिन्न मंडियों के मॉडल भाव की तुलना',
    clearSelection: 'चयन हटाएं',
    compareEmpty: 'इन फ़िल्टर के लिए तुलना हेतु कोई आधिकारिक रिकॉर्ड उपलब्ध नहीं है।',
    compareNote:
      'ये वास्तविक AGMARKNET रिकॉर्ड हैं। परिवहन, ग्रेडिंग, हमाली और कमीशन के बाद किसान को मिलने वाला वास्तविक मूल्य भिन्न हो सकता है।',
    historyHeading: 'ऐतिहासिक भाव रुझान',
    days7: '7 दिन',
    days30: '30 दिन',
    historyUnavailableNote:
      'आधिकारिक AGMARKNET दैनिक फ़ीड केवल नवीनतम एकल रिपोर्टिंग तिथि प्रदान करती है, इसलिए कई दिनों का ग्राफ़ उपलब्ध नहीं है। कोई काल्पनिक डेटा नहीं दिखाया जाता।',
    guideHeading: 'मंडी भाव को समझें',
    minExplainTitle: 'न्यूनतम भाव',
    minExplainText: 'उस दिन मंडी में सबसे कम बिका हुआ भाव (आमतौर पर छोटे आकार या कम गुणवत्ता वाली उपज)।',
    maxExplainTitle: 'अधिकतम भाव',
    maxExplainText: 'उस दिन मंडी में सबसे अधिक बिका हुआ भाव (आमतौर पर सर्वोत्तम गुणवत्ता वाली उपज)।',
    modalExplainTitle: 'मॉडल भाव',
    modalExplainText: 'वह सामान्य भाव जिस पर उस दिन सबसे अधिक मात्रा में बिक्री हुई — किसानों के लिए सबसे उपयोगी मानक।',
    sourceLabel: 'डेटा स्रोत',
    sourceValue: 'भारत सरकार — data.gov.in (AGMARKNET)',
    variationNote: 'मंडी भाव बाजार, किस्म, गुणवत्ता, नमी और तिथि के अनुसार बदलते हैं।',
    arrivalQtyNote: 'इस दैनिक data.gov.in फ़ीड में आवक मात्रा (arrival quantity) शामिल नहीं है।',
    loading: 'भारत सरकार (data.gov.in) से लाइव मंडी भाव लोड हो रहे हैं...',
    emptyRecords: 'चयनित फ़िल्टर के लिए कोई वास्तविक मंडी रिकॉर्ड नहीं मिला। कृपया सभी जिले/मंडियां या अन्य तिथि चुनें।',
    keyMissingTitle: 'data.gov.in API कुंजी अनुपलब्ध',
    keyMissingDesc: 'लाइव भाव लोड करने के लिए backend/.env में DATA_GOV_API_KEY सेट करें और FastAPI पुनः प्रारंभ करें।',
    invalidKeyTitle: 'अमान्य API कुंजी',
    invalidKeyDesc: 'data.gov.in ने DATA_GOV_API_KEY को अस्वीकार कर दिया (HTTP 401/403)। कृपया backend/.env जांचें।',
    rateLimitTitle: 'API सीमा समाप्त',
    rateLimitDesc: 'data.gov.in ने अस्थायी रूप से अनुरोध सीमित किए हैं (HTTP 429)। कृपया थोड़ी देर बाद पुनः प्रयास करें।',
    apiUnavailableTitle: 'मंडी भाव सेवा अनुपलब्ध',
    apiUnavailableDesc: 'भारत सरकार की data.gov.in सेवा से अभी संपर्क नहीं हो सका। कृपया पुनः प्रयास करें।',
    cachedFallbackBadge: 'अस्थायी समस्या के कारण पहले से सहेजे गए आधिकारिक रिकॉर्ड दिखाए जा रहे हैं।',
    cachedFreshBadge: 'अनावश्यक API कॉल बचाने के लिए हाल ही के आधिकारिक कैश से दिखाया जा रहा है।',
    disclaimer:
      'यहाँ दिखाए गए सभी भाव सीधे भारत सरकार के data.gov.in (Resource 9ef84268-d588-465a-a308-a864a43d0070) से प्राप्त हैं। कोई भी नकली या अनुमानित भाव नहीं दिखाया जाता।',
  },
  te: {
    title: 'టమాటా మార్కెట్ ధరలు',
    subtitle:
      'భారత ప్రభుత్వ మార్కెట్ల (AGMARKNET / data.gov.in) నుండి టమాటా మరియు ఇతర పంటల రోజువారీ అధికారిక మండి ధరలను చూడండి.',
    lastUpdated: 'చివరి అప్‌డేట్',
    reportingDateLabel: 'నివేదిక తేదీ',
    state: 'రాష్ట్రం',
    commodity: 'పంట / సరుకు',
    district: 'జిల్లా',
    market: 'మార్కెట్ / మండి',
    date: 'తేదీ',
    allDistricts: 'అన్ని జిల్లాలు',
    allMarkets: 'అన్ని మార్కెట్లు',
    searchBtn: 'ధరలు చూడండి',
    resetBtn: 'రీసెట్',
    retryBtn: 'మళ్ళీ ప్రయత్నించండి',
    listenSummary: 'సారాంశం వినండి',
    pause: 'పాజ్',
    resume: 'కొనసాగించు',
    stop: 'ఆపు',
    minCard: 'కనిష్ట ధర',
    maxCard: 'గరిష్ట ధర',
    modalCard: 'మోడల్ ధర (మధ్యగతం)',
    unitLabel: 'రూపాయలు / క్వింటాల్ (100 కిలోలు)',
    notAvailable: 'అందుబాటులో లేదు',
    tableHeading: 'మార్కెట్ పోలిక పట్టిక',
    recordsLabel: 'రికార్డులు',
    colCompare: 'పోలిక',
    colDistrict: 'జిల్లా',
    colMarket: 'మార్కెట్',
    colCommodity: 'పంట',
    colVariety: 'రకం',
    colMin: 'కనిష్ట ధర',
    colMax: 'గరిష్ట ధర',
    colModal: 'మోడల్ ధర',
    colDate: 'నివేదిక తేదీ',
    prevBtn: 'మునుపటి',
    nextBtn: 'తదుపరి',
    pageLabel: 'పేజీ',
    compareHeading: 'వివిధ మార్కెట్ల మోడల్ ధరల పోలిక',
    clearSelection: 'ఎంపికను క్లియర్ చేయండి',
    compareEmpty: 'ఈ ఫిల్టర్లకు పోల్చడానికి అధికారిక రికార్డులు అందుబాటులో లేవు.',
    compareNote:
      'ఇవి నిజమైన AGMARKNET రికార్డులు. రవాణా, గ్రేడింగ్, హమాలీ మరియు కమీషన్ తర్వాత రైతుకు అందే అసలు ధర మారవచ్చు.',
    historyHeading: 'ధరల చరిత్ర',
    days7: '7 రోజులు',
    days30: '30 రోజులు',
    historyUnavailableNote:
      'అధికారిక AGMARKNET రోజువారీ ఫీడ్ తాజా ఒక్క నివేదిక తేదీని మాత్రమే ఇస్తుంది, కాబట్టి బహుళ రోజుల గ్రాఫ్ అందుబాటులో లేదు. కల్పిత ధరలు చూపబడవు.',
    guideHeading: 'మండి ధరలను అర్థం చేసుకోండి',
    minExplainTitle: 'కనిష్ట ధర',
    minExplainText: 'ఆ రోజు మార్కెట్‌లో నమోదైన అతి తక్కువ ధర (సాధారణంగా తక్కువ గ్రేడ్ లేదా చిన్న పరిమాణ పంట).',
    maxExplainTitle: 'గరిష్ట ధర',
    maxExplainText: 'ఆ రోజు మార్కెట్‌లో నమోదైన అత్యధిక ధర (సాధారణంగా నాణ్యమైన, తాజా పంట).',
    modalExplainTitle: 'మోడల్ ధర',
    modalExplainText: 'ఆ రోజు ఎక్కువ పరిమాణంలో అమ్మకాలు జరిగిన సాధారణ ధర — రైతులకు ఇది అత్యంత ఉపయోగకరమైన కొలమానం.',
    sourceLabel: 'డేటా మూలం',
    sourceValue: 'భారత ప్రభుత్వం — data.gov.in (AGMARKNET)',
    variationNote: 'మండి ధరలు మార్కెట్, రకం, నాణ్యత గ్రేడ్, తేమ మరియు తేదీని బట్టి మారుతాయి.',
    arrivalQtyNote: 'ఈ రోజువారీ data.gov.in రిసోర్స్‌లో రాక పరిమాణం (arrival quantity) అందుబాటులో లేదు.',
    loading: 'భారత ప్రభుత్వం (data.gov.in) నుండి ప్రత్యక్ష మండి ధరలు లోడ్ అవుతున్నాయి...',
    emptyRecords: 'ఎంచుకున్న ఫిల్టర్లకు నిజమైన మండి రికార్డులు దొరకలేదు. అన్ని జిల్లాలు/మార్కెట్లు లేదా మరొక తేదీ ఎంచుకోండి.',
    keyMissingTitle: 'data.gov.in API కీ లేదు',
    keyMissingDesc: 'ప్రత్యక్ష ధరల కోసం backend/.env లో DATA_GOV_API_KEY నమోదు చేసి FastAPI ను పునఃప్రారంభించండి.',
    invalidKeyTitle: 'చెల్లని API కీ',
    invalidKeyDesc: 'data.gov.in DATA_GOV_API_KEY ను తిరస్కరించింది (HTTP 401/403). దయచేసి backend/.env ను తనిఖీ చేయండి.',
    rateLimitTitle: 'API పరిమితి ముగిసింది',
    rateLimitDesc: 'data.gov.in తాత్కాలికంగా అభ్యర్థనలను పరిమితం చేసింది (HTTP 429). కొద్దిసేపటి తర్వాత మళ్ళీ ప్రయత్నించండి.',
    apiUnavailableTitle: 'మార్కెట్ ధరల API అందుబాటులో లేదు',
    apiUnavailableDesc: 'ప్రస్తుతం data.gov.in సేవ అందుబాటులో లేదు. దయచేసి మళ్ళీ ప్రయత్నించండి.',
    cachedFallbackBadge: 'తాత్కాలిక సమస్య కారణంగా గతంలో సేవ్ చేసిన అధికారిక రికార్డులు చూపబడుతున్నాయి.',
    cachedFreshBadge: 'అనవసర API కాల్స్ నివారించడానికి ఇటీవలి క్యాష్ నుండి చూపబడుతోంది.',
    disclaimer:
      'ఇక్కడ చూపే అన్ని ధరలు భారత ప్రభుత్వ data.gov.in (Resource 9ef84268-d588-465a-a308-a864a43d0070) నుండి నేరుగా తీసుకున్నవి. ఎటువంటి కల్పిత ధరలు చూపబడవు.',
  },
};

function formatInr(value: number | null | undefined, notAvailable: string): string {
  if (value === null || value === undefined || Number.isNaN(value)) return notAvailable;
  // Preserve genuine zero (0) distinctly from unavailable (null/undefined).
  return `₹${value.toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;
}

export function MarketPricesPage() {
  const { language, setLanguage } = useLanguage();
  const copy = COPY[language];
  const tts = useSpeechSynthesis();

  const [filtersMeta, setFiltersMeta] = useState<MarketFiltersData | null>(null);
  const [stateFilter, setStateFilter] = useState('Telangana');
  const [commodityFilter, setCommodityFilter] = useState('Tomato');
  const [districtFilter, setDistrictFilter] = useState('');
  const [marketFilter, setMarketFilter] = useState('');
  const [dateFilter, setDateFilter] = useState('');

  const [appliedState, setAppliedState] = useState('Telangana');
  const [appliedCommodity, setAppliedCommodity] = useState('Tomato');
  const [appliedDistrict, setAppliedDistrict] = useState('');
  const [appliedMarket, setAppliedMarket] = useState('');
  const [appliedDate, setAppliedDate] = useState('');

  const [sortBy, setSortBy] = useState('modal_price');
  const [sortOrder, setSortOrder] = useState<'asc' | 'desc'>('desc');
  const [page, setPage] = useState(1);
  const [historyDays, setHistoryDays] = useState<7 | 30>(7);
  const [selectedMarkets, setSelectedMarkets] = useState<string[]>([]);
  const [knownDistricts, setKnownDistricts] = useState<string[]>([]);
  const [knownMarkets, setKnownMarkets] = useState<string[]>([]);

  const [pricesData, setPricesData] = useState<MarketPricesData | null>(null);
  const [compareData, setCompareData] = useState<MarketCompareData | null>(null);
  const [historyData, setHistoryData] = useState<MarketHistoryData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const errorFallback = copy.apiUnavailableDesc;

  useEffect(() => {
    fetchMarketFilters()
      .then((data) => setFiltersMeta(data))
      .catch(() => setFiltersMeta(null));
  }, []);

  const loadMarketData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [prices, compare, history] = await Promise.all([
        fetchMarketPrices({
          state: appliedState,
          commodity: appliedCommodity,
          district: appliedDistrict || undefined,
          market: appliedMarket || undefined,
          arrival_date: appliedDate || undefined,
          sort_by: sortBy,
          sort_order: sortOrder,
          page,
          page_size: 20,
        }),
        fetchMarketCompare({
          state: appliedState,
          commodity: appliedCommodity,
          arrival_date: appliedDate || undefined,
          markets: selectedMarkets.length > 0 ? selectedMarkets : undefined,
        }),
        fetchMarketHistory({
          state: appliedState,
          commodity: appliedCommodity,
          market: appliedMarket || undefined,
          days: historyDays,
        }),
      ]);
      setPricesData(prices);
      setCompareData(compare);
      setHistoryData(history);
      // Remember full district/market options when unfiltered so dropdown stays usable.
      if (!appliedDistrict && prices.available_districts.length > 0) {
        setKnownDistricts(prices.available_districts);
      }
      if (!appliedMarket && prices.available_markets.length > 0) {
        setKnownMarkets(prices.available_markets);
      }
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : '__UNAVAILABLE__',
      );
      setPricesData(null);
      setCompareData(null);
      setHistoryData(null);
    } finally {
      setLoading(false);
    }
  }, [
    appliedState,
    appliedCommodity,
    appliedDistrict,
    appliedMarket,
    appliedDate,
    sortBy,
    sortOrder,
    page,
    historyDays,
    selectedMarkets,
  ]);

  useEffect(() => {
    void loadMarketData();
  }, [loadMarketData]);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    setPage(1);
    setSelectedMarkets([]);
    if (stateFilter !== appliedState || commodityFilter !== appliedCommodity) {
      setKnownDistricts([]);
      setKnownMarkets([]);
    }
    setAppliedState(stateFilter);
    setAppliedCommodity(commodityFilter);
    setAppliedDistrict(districtFilter);
    setAppliedMarket(marketFilter);
    setAppliedDate(dateFilter);
  };

  const handleReset = () => {
    setStateFilter('Telangana');
    setCommodityFilter('Tomato');
    setDistrictFilter('');
    setMarketFilter('');
    setDateFilter('');
    setAppliedState('Telangana');
    setAppliedCommodity('Tomato');
    setAppliedDistrict('');
    setAppliedMarket('');
    setAppliedDate('');
    setSelectedMarkets([]);
    setPage(1);
  };

  const toggleSort = (field: string) => {
    if (sortBy === field) {
      setSortOrder((prev) => (prev === 'desc' ? 'asc' : 'desc'));
    } else {
      setSortBy(field);
      setSortOrder('desc');
    }
    setPage(1);
  };

  const toggleCompareMarket = (marketName: string) => {
    setSelectedMarkets((prev) =>
      prev.includes(marketName) ? prev.filter((m) => m !== marketName) : [...prev, marketName],
    );
  };

  const speakMarketSummary = () => {
    if (!pricesData) return;
    if (pricesData.records.length === 0) {
      tts.speak(copy.emptyRecords, language);
      return;
    }
    const text =
      `${appliedCommodity} — ${appliedState}. ` +
      `${copy.minCard}: ${pricesData.summary.min_price ?? copy.notAvailable}, ` +
      `${copy.maxCard}: ${pricesData.summary.max_price ?? copy.notAvailable}, ` +
      `${copy.modalCard}: ${pricesData.summary.modal_price ?? copy.notAvailable} ${copy.unitLabel}. ` +
      `${copy.reportingDateLabel}: ${pricesData.summary.latest_arrival_date ?? copy.notAvailable}.`;
    tts.speak(text, language);
  };

  const states = filtersMeta?.states ?? DEFAULT_STATES;
  const commodities = filtersMeta?.commodities ?? DEFAULT_COMMODITIES;
  const districtOptions = knownDistricts.length ? knownDistricts : pricesData?.available_districts ?? [];
  const marketOptions = knownMarkets.length ? knownMarkets : pricesData?.available_markets ?? [];
  const totalPages = pricesData ? Math.max(1, Math.ceil(pricesData.total_records / pricesData.page_size)) : 1;

  const compareItems = compareData?.items ?? [];
  const maxComparePrice = Math.max(1, ...compareItems.map((i) => i.modal_price ?? i.max_price ?? 0));

  // Translate dynamic market, district, commodity, and variety labels via Sarvam AI.
  // Prices, units, and reporting dates are NEVER modified or translated as numbers.
  const marketLabelEntries = useMemo(() => {
    const out: Record<string, string> = {};
    if (language === 'en' || !pricesData) return out;
    const add = (prefix: string, val: string) => {
      if (val && val.trim()) out[`${prefix}:${val}`] = val;
    };
    for (const r of pricesData.records) {
      add('m', r.market);
      add('d', r.district);
      add('c', r.commodity);
      add('v', r.variety);
    }
    add('d', appliedState);
    add('c', appliedCommodity);
    for (const c of compareItems) {
      add('m', c.market);
      add('v', c.variety);
    }
    return out;
  }, [language, pricesData, compareItems, appliedState, appliedCommodity]);
  const marketTr = useSarvamTranslation(marketLabelEntries, language, 'en');
  const trMarket = (val: string) => marketTr.getText(`m:${val}`, val);
  const trDistrict = (val: string) => marketTr.getText(`d:${val}`, val);
  const trCommodity = (val: string) => marketTr.getText(`c:${val}`, val);
  const trVariety = (val: string) => marketTr.getText(`v:${val}`, val);

  const historyPoints = historyData?.points ?? [];
  const historyValues = historyPoints
    .map((p) => p.modal_price)
    .filter((v): v is number => v !== null && v !== undefined);
  const histMin = historyValues.length ? Math.min(...historyValues) : 0;
  const histMax = historyValues.length ? Math.max(...historyValues) : 1;
  const histSpan = Math.max(1, histMax - histMin);

  const lastUpdatedText =
    pricesData?.source_updated_date || pricesData?.fetched_at || copy.notAvailable;

  return (
    <section className="mod-page">
      <div className="container">
        <div className="mod-header">
          <div className="mod-title-row">
            <span className="mod-icon-badge" aria-hidden="true">
              <TrendingUp size={24} />
            </span>
            <div>
              <h1 className="mod-title">{copy.title}</h1>
              <p className="mod-subtitle">{copy.subtitle}</p>
              <p className="mod-meta-line" style={{ margin: '0.25rem 0 0' }}>
                <strong>{copy.lastUpdated}:</strong> {lastUpdatedText}
                {pricesData?.summary.latest_arrival_date
                  ? ` · ${copy.reportingDateLabel}: ${pricesData.summary.latest_arrival_date}`
                  : ''}
              </p>
            </div>
          </div>

          <div className="mod-lang-pills" role="group" aria-label="Market prices language selector">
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

        <form className="mod-filter-bar" onSubmit={handleSearch}>
          <div className="mod-grid-market-filters">
            <div className="mod-field">
              <label htmlFor="mp-state">{copy.state}</label>
              <select
                id="mp-state"
                className="mod-select"
                value={stateFilter}
                onChange={(e) => {
                  setStateFilter(e.target.value);
                  setDistrictFilter('');
                  setMarketFilter('');
                }}
              >
                {states.map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </select>
            </div>

            <div className="mod-field">
              <label htmlFor="mp-commodity">{copy.commodity}</label>
              <select
                id="mp-commodity"
                className="mod-select"
                value={commodityFilter}
                onChange={(e) => {
                  setCommodityFilter(e.target.value);
                  setDistrictFilter('');
                  setMarketFilter('');
                }}
              >
                {commodities.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>

            <div className="mod-field">
              <label htmlFor="mp-district">{copy.district}</label>
              <select
                id="mp-district"
                className="mod-select"
                value={districtFilter}
                onChange={(e) => setDistrictFilter(e.target.value)}
              >
                <option value="">{copy.allDistricts}</option>
                {districtOptions.map((d) => (
                  <option key={d} value={d}>
                    {d}
                  </option>
                ))}
              </select>
            </div>

            <div className="mod-field">
              <label htmlFor="mp-market">{copy.market}</label>
              <select
                id="mp-market"
                className="mod-select"
                value={marketFilter}
                onChange={(e) => setMarketFilter(e.target.value)}
              >
                <option value="">{copy.allMarkets}</option>
                {marketOptions.map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))}
              </select>
            </div>

            <div className="mod-field">
              <label htmlFor="mp-date">{copy.date}</label>
              <input
                id="mp-date"
                type="date"
                className="mod-input"
                value={dateFilter}
                onChange={(e) => setDateFilter(e.target.value)}
              />
            </div>
          </div>

          <div style={{ display: 'flex', gap: '0.6rem', flexWrap: 'wrap', marginTop: '0.85rem', alignItems: 'center' }}>
            <button type="submit" className="btn btn-primary mod-btn-sm">
              <Search size={14} />
              {copy.searchBtn}
            </button>
            <button type="button" className="btn btn-secondary mod-btn-sm" onClick={handleReset}>
              <RefreshCw size={14} />
              {copy.resetBtn}
            </button>
            <button
              type="button"
              className="btn btn-secondary mod-btn-sm"
              onClick={speakMarketSummary}
              disabled={!pricesData}
            >
              <Volume2 size={14} />
              {copy.listenSummary}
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
        </form>

        {error && (
          <div className="mod-banner mod-banner-danger" role="alert">
            <AlertCircle size={18} style={{ flexShrink: 0, marginTop: 2 }} />
            <div style={{ flex: 1 }}>
              <strong>{copy.apiUnavailableTitle}:</strong>{' '}
              {error === '__UNAVAILABLE__' ? errorFallback : error}
            </div>
            <button type="button" className="btn btn-secondary mod-btn-sm" onClick={() => void loadMarketData()}>
              {copy.retryBtn}
            </button>
          </div>
        )}

        {!loading && pricesData?.status === 'api_key_missing' && (
          <div className="mod-banner mod-banner-warn" role="status">
            <Info size={19} style={{ flexShrink: 0, marginTop: 2 }} />
            <div style={{ flex: 1 }}>
              <strong>{copy.keyMissingTitle}</strong>
              <p style={{ margin: '0.2rem 0 0' }}>{copy.keyMissingDesc}</p>
            </div>
            <button type="button" className="btn btn-secondary mod-btn-sm" onClick={() => void loadMarketData()}>
              {copy.retryBtn}
            </button>
          </div>
        )}

        {!loading && pricesData?.status === 'invalid_api_key' && (
          <div className="mod-banner mod-banner-danger" role="status">
            <AlertCircle size={18} style={{ flexShrink: 0, marginTop: 2 }} />
            <div style={{ flex: 1 }}>
              <strong>{copy.invalidKeyTitle}</strong>
              <p style={{ margin: '0.2rem 0 0' }}>{copy.invalidKeyDesc}</p>
            </div>
            <button type="button" className="btn btn-secondary mod-btn-sm" onClick={() => void loadMarketData()}>
              {copy.retryBtn}
            </button>
          </div>
        )}

        {!loading && pricesData?.status === 'rate_limited' && (
          <div className="mod-banner mod-banner-warn" role="status">
            <Clock size={18} style={{ flexShrink: 0, marginTop: 2 }} />
            <div style={{ flex: 1 }}>
              <strong>{copy.rateLimitTitle}</strong>
              <p style={{ margin: '0.2rem 0 0' }}>{copy.rateLimitDesc}</p>
            </div>
            <button type="button" className="btn btn-secondary mod-btn-sm" onClick={() => void loadMarketData()}>
              {copy.retryBtn}
            </button>
          </div>
        )}

        {!loading && pricesData?.status === 'source_unavailable' && (
          <div className="mod-banner mod-banner-danger" role="status">
            <AlertCircle size={18} style={{ flexShrink: 0, marginTop: 2 }} />
            <div style={{ flex: 1 }}>
              <strong>{copy.apiUnavailableTitle}</strong>
              <p style={{ margin: '0.2rem 0 0' }}>{copy.apiUnavailableDesc}</p>
            </div>
            <button type="button" className="btn btn-secondary mod-btn-sm" onClick={() => void loadMarketData()}>
              {copy.retryBtn}
            </button>
          </div>
        )}

        {!loading && pricesData?.status === 'cached_fallback' && (
          <div className="mod-banner mod-banner-warn" role="status">
            <Clock size={18} style={{ flexShrink: 0, marginTop: 2 }} />
            <div>{copy.cachedFallbackBadge}</div>
          </div>
        )}

        {!loading && pricesData?.status === 'ok' && pricesData.is_cached && (
          <div className="mod-banner mod-banner-info">
            <Clock size={17} style={{ flexShrink: 0, marginTop: 2 }} />
            <div>{copy.cachedFreshBadge}</div>
          </div>
        )}

        {loading ? (
          <div className="mod-empty">{copy.loading}</div>
        ) : (
          <>
            <div className="mod-grid-3">
              <div className="mod-summary-card">
                <div className="mod-summary-label">{copy.minCard}</div>
                <div className="mod-summary-value">
                  {formatInr(pricesData?.summary.min_price, copy.notAvailable)}
                </div>
                <div className="mod-summary-unit">{copy.unitLabel}</div>
              </div>

              <div className="mod-summary-card">
                <div className="mod-summary-label">{copy.maxCard}</div>
                <div className="mod-summary-value">
                  {formatInr(pricesData?.summary.max_price, copy.notAvailable)}
                </div>
                <div className="mod-summary-unit">{copy.unitLabel}</div>
              </div>

              <div className="mod-summary-card">
                <div className="mod-summary-label">{copy.modalCard}</div>
                <div className="mod-summary-value">
                  {formatInr(pricesData?.summary.modal_price, copy.notAvailable)}
                </div>
                <div className="mod-summary-unit">
                  {pricesData?.summary.latest_arrival_date
                    ? `${copy.reportingDateLabel}: ${pricesData.summary.latest_arrival_date}`
                    : copy.unitLabel}
                </div>
              </div>
            </div>

            <div className="mod-section-card">
              <div className="mod-section-head">
                <h2>
                  {copy.tableHeading} — {trCommodity(appliedCommodity)} ({marketTr.getText(`d:${appliedState}`, appliedState)})
                </h2>
                <span className="mod-meta-line">
                  {pricesData ? `${pricesData.total_records} ${copy.recordsLabel}` : `0 ${copy.recordsLabel}`}
                  {language !== 'en' && marketTr.status === 'translated' ? ' · Sarvam AI' : ''}
                </span>
              </div>

              {language !== 'en' && marketTr.status === 'error' && marketTr.errorMessage && (
                <div className="mod-banner mod-banner-warn" role="status" style={{ marginBottom: '0.75rem' }}>
                  <AlertCircle size={16} />
                  <span>{marketTr.errorMessage}</span>
                </div>
              )}

              {!pricesData || pricesData.records.length === 0 ? (
                <div className="mod-empty">{copy.emptyRecords}</div>
              ) : (
                <>
                  <div className="mod-table-wrap">
                    <table className="mod-table">
                      <thead>
                        <tr>
                          <th>{copy.colCompare}</th>
                          <th>
                            <button type="button" className="mod-sort-btn" onClick={() => toggleSort('market')}>
                              {copy.colMarket} <ArrowUpDown size={12} />
                            </button>
                          </th>
                          <th>
                            <button type="button" className="mod-sort-btn" onClick={() => toggleSort('district')}>
                              {copy.colDistrict} <ArrowUpDown size={12} />
                            </button>
                          </th>
                          <th>{copy.colCommodity}</th>
                          <th>
                            <button type="button" className="mod-sort-btn" onClick={() => toggleSort('variety')}>
                              {copy.colVariety} <ArrowUpDown size={12} />
                            </button>
                          </th>
                          <th>
                            <button type="button" className="mod-sort-btn" onClick={() => toggleSort('min_price')}>
                              {copy.colMin} <ArrowUpDown size={12} />
                            </button>
                          </th>
                          <th>
                            <button type="button" className="mod-sort-btn" onClick={() => toggleSort('max_price')}>
                              {copy.colMax} <ArrowUpDown size={12} />
                            </button>
                          </th>
                          <th>
                            <button type="button" className="mod-sort-btn" onClick={() => toggleSort('modal_price')}>
                              {copy.colModal} <ArrowUpDown size={12} />
                            </button>
                          </th>
                          <th>
                            <button type="button" className="mod-sort-btn" onClick={() => toggleSort('arrival_date')}>
                              {copy.colDate} <ArrowUpDown size={12} />
                            </button>
                          </th>
                        </tr>
                      </thead>
                      <tbody>
                        {pricesData.records.map((rec, idx) => (
                          <tr key={`${rec.market}-${rec.variety}-${rec.arrival_date}-${idx}`}>
                            <td>
                              <input
                                type="checkbox"
                                aria-label={`Compare ${rec.market}`}
                                checked={selectedMarkets.includes(rec.market)}
                                onChange={() => toggleCompareMarket(rec.market)}
                              />
                            </td>
                            <td><strong>{trMarket(rec.market)}</strong></td>
                            <td>{trDistrict(rec.district)}</td>
                            <td>{trCommodity(rec.commodity)}</td>
                            <td>{trVariety(rec.variety)}</td>
                            <td>{formatInr(rec.min_price, copy.notAvailable)}</td>
                            <td>{formatInr(rec.max_price, copy.notAvailable)}</td>
                            <td><strong>{formatInr(rec.modal_price, copy.notAvailable)}</strong></td>
                            <td>{rec.arrival_date}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>

                  <div className="mod-pagination">
                    <span>
                      {copy.pageLabel} {pricesData.page} / {totalPages}
                    </span>
                    <div style={{ display: 'flex', gap: '0.5rem' }}>
                      <button
                        type="button"
                        className="btn btn-secondary mod-btn-sm"
                        disabled={page <= 1}
                        onClick={() => setPage((p) => Math.max(1, p - 1))}
                      >
                        {copy.prevBtn}
                      </button>
                      <button
                        type="button"
                        className="btn btn-secondary mod-btn-sm"
                        disabled={page >= totalPages}
                        onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                      >
                        {copy.nextBtn}
                      </button>
                    </div>
                  </div>
                </>
              )}
            </div>

            <div className="mod-section-card">
              <div className="mod-section-head">
                <h2 style={{ display: 'inline-flex', alignItems: 'center', gap: '0.45rem' }}>
                  <BarChart3 size={19} />
                  {copy.compareHeading}
                </h2>
                {selectedMarkets.length > 0 && (
                  <button
                    type="button"
                    className="btn btn-secondary mod-btn-sm"
                    onClick={() => setSelectedMarkets([])}
                  >
                    {copy.clearSelection} ({selectedMarkets.length})
                  </button>
                )}
              </div>

              {compareItems.length === 0 ? (
                <div className="mod-empty">{copy.compareEmpty}</div>
              ) : (
                <>
                  <svg
                    viewBox={`0 0 760 ${Math.max(120, compareItems.length * 36 + 24)}`}
                    width="100%"
                    role="img"
                    aria-label={copy.compareHeading}
                    style={{ maxWidth: 820, display: 'block' }}
                  >
                    {compareItems.map((item, idx) => {
                      const val = item.modal_price ?? 0;
                      const barW = Math.max(4, (val / maxComparePrice) * 380);
                      const y = idx * 36 + 14;
                      return (
                        <g key={`${item.market}-${item.variety}-${idx}`}>
                          <text x="0" y={y + 16} fontSize="12" fill="#14452f" fontWeight="600">
                            {`${trMarket(item.market)} (${trVariety(item.variety)})`.slice(0, 32)}
                          </text>
                          <rect x="260" y={y + 2} width="380" height="20" rx="6" fill="#edf6ef" />
                          <rect x="260" y={y + 2} width={barW} height="20" rx="6" fill="#1f6f43" />
                          <text x="652" y={y + 16} fontSize="12" fill="#1b2a22" fontWeight="700">
                            {formatInr(item.modal_price, copy.notAvailable)}
                          </text>
                        </g>
                      );
                    })}
                  </svg>
                  <p className="mod-meta-line" style={{ marginTop: '0.5rem' }}>
                    {copy.compareNote}
                  </p>
                </>
              )}
            </div>

            <div className="mod-section-card">
              <div className="mod-section-head">
                <h2>{copy.historyHeading}</h2>
                <div style={{ display: 'inline-flex', gap: '0.35rem' }}>
                  <button
                    type="button"
                    className={`mod-chip ${historyDays === 7 ? 'active' : ''}`}
                    onClick={() => setHistoryDays(7)}
                  >
                    {copy.days7}
                  </button>
                  <button
                    type="button"
                    className={`mod-chip ${historyDays === 30 ? 'active' : ''}`}
                    onClick={() => setHistoryDays(30)}
                  >
                    {copy.days30}
                  </button>
                </div>
              </div>

              {historyData?.status === 'ok' && historyPoints.length >= 2 ? (
                <svg
                  viewBox="0 0 680 210"
                  width="100%"
                  role="img"
                  aria-label={copy.historyHeading}
                  style={{ maxWidth: 740, display: 'block' }}
                >
                  <line x1="60" y1="20" x2="60" y2="170" stroke="#cfe3d4" />
                  <line x1="60" y1="170" x2="650" y2="170" stroke="#cfe3d4" />
                  <polyline
                    fill="none"
                    stroke="#1f6f43"
                    strokeWidth="3"
                    points={historyPoints
                      .map((pt, idx) => {
                        const x = 70 + (idx / Math.max(1, historyPoints.length - 1)) * 560;
                        const val = pt.modal_price ?? histMin;
                        const y = 160 - ((val - histMin) / histSpan) * 125;
                        return `${x},${y}`;
                      })
                      .join(' ')}
                  />
                  {historyPoints.map((pt, idx) => {
                    const x = 70 + (idx / Math.max(1, historyPoints.length - 1)) * 560;
                    const val = pt.modal_price ?? histMin;
                    const y = 160 - ((val - histMin) / histSpan) * 125;
                    return (
                      <g key={pt.arrival_date}>
                        <circle cx={x} cy={y} r="4.5" fill="#14532d" />
                        <text x={x} y={190} fontSize="10" textAnchor="middle" fill="#4a5d52">
                          {pt.arrival_date}
                        </text>
                        <text x={x} y={y - 10} fontSize="10" textAnchor="middle" fill="#14532d" fontWeight="600">
                          {formatInr(pt.modal_price, copy.notAvailable)}
                        </text>
                      </g>
                    );
                  })}
                </svg>
              ) : (
                <div className="mod-empty">{copy.historyUnavailableNote}</div>
              )}
            </div>

            <div className="mod-section-card">
              <div className="mod-section-head">
                <h2>{copy.guideHeading}</h2>
              </div>
              <div className="mod-grid-3">
                <div className="mod-benefit-box">
                  <strong>{copy.minExplainTitle}</strong>
                  {copy.minExplainText}
                </div>
                <div className="mod-benefit-box">
                  <strong>{copy.maxExplainTitle}</strong>
                  {copy.maxExplainText}
                </div>
                <div className="mod-benefit-box">
                  <strong>{copy.modalExplainTitle}</strong>
                  {copy.modalExplainText}
                </div>
              </div>
              <p className="mod-meta-line" style={{ marginTop: '0.75rem' }}>
                <strong>{copy.sourceLabel}:</strong> {copy.sourceValue}
                {pricesData?.summary.latest_arrival_date
                  ? ` · ${copy.reportingDateLabel}: ${pricesData.summary.latest_arrival_date}`
                  : ''}
                {' · '}
                {copy.variationNote} {copy.arrivalQtyNote}
              </p>
            </div>
          </>
        )}

        <p className="mod-disclaimer">{copy.disclaimer}</p>
      </div>
    </section>
  );
}
