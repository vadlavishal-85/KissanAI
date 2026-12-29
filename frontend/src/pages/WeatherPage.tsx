import { useCallback, useEffect, useState, type FormEvent } from 'react';
import {
  AlertCircle,
  Cloud,
  CloudFog,
  CloudLightning,
  CloudRain,
  CloudSun,
  Compass,
  Droplets,
  MapPin,
  RefreshCw,
  Search,
  Sun,
  Thermometer,
  Wind,
} from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import {
  describeWeatherCode,
  fetchFullOpenMeteoWeather,
  searchLocations,
  TELANGANA_LOCATIONS,
  windDirectionLabel,
  type FullWeatherData,
  type GeocodedLocation,
} from '../services/weatherClient';
import type { LanguageCode } from '../types/api';
import '../styles/modules.css';

interface WeatherCopy {
  title: string;
  subtitle: string;
  searchPlaceholder: string;
  searchBtn: string;
  searching: string;
  noSearchResults: string;
  searchError: string;
  quickDistricts: string;
  refreshBtn: string;
  retryBtn: string;
  lastUpdated: string;
  feelsLike: string;
  humidity: string;
  wind: string;
  rainfall: string;
  rainProb: string;
  todayRange: string;
  max: string;
  min: string;
  hourlyHeading: string;
  dailyHeading: string;
  precautionsHeading: string;
  precautionsDisclaimer: string;
  rainTipTitle: string;
  rainTipBody: string;
  humidityTipTitle: string;
  humidityTipBody: string;
  heatTipTitle: string;
  heatTipBody: string;
  windTipTitle: string;
  windTipBody: string;
  loading: string;
  errorTitle: string;
  errorBody: string;
  attribution: string;
  na: string;
}

const COPY: Record<LanguageCode, WeatherCopy> = {
  en: {
    title: 'Weather & Farming Forecast',
    subtitle:
      'Live local weather, hourly outlook, and 7-day forecast powered by Open-Meteo for Telangana and Indian farming regions.',
    searchPlaceholder: 'Search city or district (e.g., Warangal, Guntur, Pune)...',
    searchBtn: 'Search',
    searching: 'Searching...',
    noSearchResults: 'No matching locations found. Try another spelling.',
    searchError: 'Unable to search locations right now.',
    quickDistricts: 'Telangana Districts:',
    refreshBtn: 'Refresh',
    retryBtn: 'Retry',
    lastUpdated: 'Last Updated',
    feelsLike: 'Feels Like',
    humidity: 'Humidity',
    wind: 'Wind',
    rainfall: 'Rainfall',
    rainProb: 'Rain Chance',
    todayRange: "Today's High / Low",
    max: 'Max',
    min: 'Min',
    hourlyHeading: 'Next 24 Hours Forecast',
    dailyHeading: '7-Day Forecast',
    precautionsHeading: 'General Weather Precautions for Tomato Farming',
    precautionsDisclaimer:
      'General field-care guidance only — not a disease diagnosis or pesticide prescription. Consult your local agriculture officer for crop-specific action.',
    rainTipTitle: 'Rainfall Care',
    rainTipBody:
      'Keep field drainage channels clear to avoid waterlogging around tomato roots. Delay field operations when soil is very wet.',
    humidityTipTitle: 'High Humidity Care',
    humidityTipBody:
      'Maintain proper plant spacing and airflow through the canopy. Scout leaves regularly during humid mornings.',
    heatTipTitle: 'High Temperature Care',
    heatTipBody:
      'Irrigate during cooler morning or evening hours and use organic mulching where suitable to conserve soil moisture.',
    windTipTitle: 'Strong Wind Care',
    windTipBody:
      'Check staking, trellises, and ties on tall tomato plants so stems and fruiting branches remain supported.',
    loading: 'Loading live weather from Open-Meteo...',
    errorTitle: 'Weather Data Unavailable',
    errorBody: 'Could not retrieve live forecast from Open-Meteo. Please check your connection and retry.',
    attribution: 'Weather data by Open-Meteo.com (free non-commercial API, no API key required).',
    na: 'N/A',
  },
  hi: {
    title: 'मौसम और कृषि पूर्वानुमान',
    subtitle:
      'तेलंगाना और भारत के कृषि क्षेत्रों के लिए Open-Meteo द्वारा संचालित लाइव मौसम, प्रति घंटे और 7-दिन का पूर्वानुमान।',
    searchPlaceholder: 'शहर या जिला खोजें (जैसे वारंगल, गुंटूर, पुणे)...',
    searchBtn: 'खोजें',
    searching: 'खोज जारी...',
    noSearchResults: 'कोई मिलान स्थान नहीं मिला। दूसरी वर्तनी आज़माएं।',
    searchError: 'अभी स्थान खोजा नहीं जा सका।',
    quickDistricts: 'तेलंगाना जिले:',
    refreshBtn: 'ताज़ा करें',
    retryBtn: 'पुनः प्रयास करें',
    lastUpdated: 'अंतिम अपडेट',
    feelsLike: 'महसूस तापमान',
    humidity: 'नमी',
    wind: 'हवा',
    rainfall: 'वर्षा',
    rainProb: 'वर्षा संभावना',
    todayRange: 'आज अधिकतम / न्यूनतम',
    max: 'अधिकतम',
    min: 'न्यूनतम',
    hourlyHeading: 'अगले 24 घंटे का पूर्वानुमान',
    dailyHeading: '7-दिन का पूर्वानुमान',
    precautionsHeading: 'टमाटर की खेती के लिए सामान्य मौसम सावधानियां',
    precautionsDisclaimer:
      'केवल सामान्य खेत देखभाल मार्गदर्शन — यह रोग निदान या कीटनाशक सलाह नहीं है। विशेष सलाह के लिए कृषि अधिकारी से मिलें।',
    rainTipTitle: 'वर्षा में देखभाल',
    rainTipBody:
      'जड़ों के पास जलभराव रोकने के लिए खेत की जल निकासी नालियां साफ़ रखें। अधिक गीली मिट्टी में खेत के काम टालें।',
    humidityTipTitle: 'अधिक नमी में देखभाल',
    humidityTipBody:
      'पौधों के बीच उचित दूरी और हवा का प्रवाह बनाए रखें। उमस भरी सुबह में पत्तियों की नियमित जांच करें।',
    heatTipTitle: 'उच्च तापमान में देखभाल',
    heatTipBody:
      'सुबह या शाम के ठंडे समय में सिंचाई करें और नमी बचाने के लिए उपयुक्त मल्चिंग का उपयोग करें।',
    windTipTitle: 'तेज़ हवा में देखभाल',
    windTipBody:
      'लंबे टमाटर पौधों के सहारे (स्टेकिंग/रस्सी) की जांच करें ताकि टहनियां और फल सुरक्षित रहें।',
    loading: 'Open-Meteo से लाइव मौसम लोड हो रहा है...',
    errorTitle: 'मौसम डेटा उपलब्ध नहीं',
    errorBody: 'Open-Meteo से लाइव पूर्वानुमान प्राप्त नहीं हो सका। कृपया पुनः प्रयास करें।',
    attribution: 'मौसम डेटा स्रोत: Open-Meteo.com (निःशुल्क गैर-व्यावसायिक API)।',
    na: 'उपलब्ध नहीं',
  },
  te: {
    title: 'వాతావరణం & వ్యవసాయ సూచనలు',
    subtitle:
      'తెలంగాణ మరియు ఇతర ప్రాంతాల కోసం Open-Meteo ద్వారా ప్రత్యక్ష వాతావరణం, గంటలవారీ మరియు 7 రోజుల సూచనలు.',
    searchPlaceholder: 'నగరం లేదా జిల్లా వెతకండి (ఉదా., వరంగల్, గుంటూరు, పూణే)...',
    searchBtn: 'వెతకండి',
    searching: 'వెతుకుతోంది...',
    noSearchResults: 'సరిపోయే ప్రాంతాలు దొరకలేదు. వేరే పేరు ప్రయత్నించండి.',
    searchError: 'ప్రస్తుతం ప్రాంతం వెతకలేకపోయాము.',
    quickDistricts: 'తెలంగాణ జిల్లాలు:',
    refreshBtn: 'రిఫ్రెష్',
    retryBtn: 'మళ్ళీ ప్రయత్నించండి',
    lastUpdated: 'చివరి అప్‌డేట్',
    feelsLike: 'అనిపించే ఉష్ణోగ్రత',
    humidity: 'తేమ',
    wind: 'గాలి',
    rainfall: 'వర్షపాతం',
    rainProb: 'వర్షం అవకాశం',
    todayRange: 'ఈరోజు గరిష్టం / కనిష్టం',
    max: 'గరిష్టం',
    min: 'కనిష్టం',
    hourlyHeading: 'తదుపరి 24 గంటల సూచన',
    dailyHeading: '7 రోజుల వాతావరణ సూచన',
    precautionsHeading: 'టమాటా సాగుకు సాధారణ వాతావరణ జాగ్రత్తలు',
    precautionsDisclaimer:
      'ఇది సాధారణ పంట సంరక్షణ మార్గదర్శనం మాత్రమే — వ్యాధి నిర్ధారణ లేదా పురుగుమందు సూచన కాదు. నిపుణులను సంప్రదించండి.',
    rainTipTitle: 'వర్షంలో జాగ్రత్తలు',
    rainTipBody:
      'వేర్ల వద్ద నీరు నిల్వ ఉండకుండా మురుగునీటి కాలువలను శుభ్రంగా ఉంచండి. నేల బాగా తడిగా ఉన్నప్పుడు పనులను వాయిదా వేయండి.',
    humidityTipTitle: 'అధిక తేమలో జాగ్రత్తలు',
    humidityTipBody:
      'మొక్కల మధ్య సరైన దూరం మరియు గాలి ప్రవాహం ఉండేలా చూసుకోండి. తేమగా ఉన్న ఉదయం వేళల్లో ఆకులను పరిశీలించండి.',
    heatTipTitle: 'అధిక ఉష్ణోగ్రతలో జాగ్రత్తలు',
    heatTipBody:
      'ఉదయం లేదా సాయంత్రం చల్లటి వేళల్లో నీరు పెట్టండి మరియు తేమ నిలుపుకునేందుకు మల్చింగ్ వాడండి.',
    windTipTitle: 'బలమైన గాలులలో జాగ్రత్తలు',
    windTipBody:
      'టమాటా మొక్కల కర్రలు/ఆధారాలను తనిఖీ చేసి కొమ్మలు విరిగిపోకుండా కట్టండి.',
    loading: 'Open-Meteo నుండి ప్రత్యక్ష వాతావరణం లోడ్ అవుతోంది...',
    errorTitle: 'వాతావరణ సమాచారం అందుబాటులో లేదు',
    errorBody: 'Open-Meteo నుండి ప్రత్యక్ష సూచన పొందలేకపోయాము. దయచేసి మళ్ళీ ప్రయత్నించండి.',
    attribution: 'వాతావరణ డేటా మూలం: Open-Meteo.com (ఉచిత నాన్-కమర్షియల్ API).',
    na: 'అందుబాటులో లేదు',
  },
};

function WeatherIcon({ code, size = 28 }: { code: number; size?: number }) {
  if (code === 0) return <Sun size={size} color="#f59e0b" aria-hidden="true" />;
  if (code <= 2) return <CloudSun size={size} color="#2563eb" aria-hidden="true" />;
  if (code === 3) return <Cloud size={size} color="#64748b" aria-hidden="true" />;
  if (code >= 45 && code <= 48) return <CloudFog size={size} color="#64748b" aria-hidden="true" />;
  if (code >= 95) return <CloudLightning size={size} color="#7c3aed" aria-hidden="true" />;
  if (code >= 51) return <CloudRain size={size} color="#0284c7" aria-hidden="true" />;
  return <CloudSun size={size} color="#2563eb" aria-hidden="true" />;
}

interface SelectedPlace {
  name: string;
  subtitle?: string;
  lat: number;
  lon: number;
}

export function WeatherPage() {
  const { language } = useLanguage();
  const copy = COPY[language];

  const [place, setPlace] = useState<SelectedPlace>({
    name: TELANGANA_LOCATIONS[0].name,
    subtitle: 'Telangana, India',
    lat: TELANGANA_LOCATIONS[0].lat,
    lon: TELANGANA_LOCATIONS[0].lon,
  });

  const [searchInput, setSearchInput] = useState('');
  const [searchResults, setSearchResults] = useState<GeocodedLocation[]>([]);
  const [searching, setSearching] = useState(false);
  const [searchMsg, setSearchMsg] = useState<string | null>(null);

  const [weather, setWeather] = useState<FullWeatherData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);

  const loadWeather = useCallback(async (target: SelectedPlace) => {
    setLoading(true);
    setError(false);
    try {
      const data = await fetchFullOpenMeteoWeather(target.lat, target.lon);
      setWeather(data);
    } catch {
      setWeather(null);
      setError(true);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadWeather(place);
  }, [place, loadWeather]);

  const handleSearchSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (searchInput.trim().length < 2) return;
    setSearching(true);
    setSearchMsg(null);
    setSearchResults([]);
    try {
      const results = await searchLocations(searchInput);
      if (results.length === 0) {
        setSearchMsg(copy.noSearchResults);
      } else {
        setSearchResults(results);
      }
    } catch {
      setSearchMsg(copy.searchError);
    } finally {
      setSearching(false);
    }
  };

  const selectGeocoded = (loc: GeocodedLocation) => {
    setPlace({
      name: loc.name,
      subtitle: [loc.admin1, loc.country].filter(Boolean).join(', '),
      lat: loc.lat,
      lon: loc.lon,
    });
    setSearchResults([]);
    setSearchMsg(null);
  };

  const selectTelanganaDistrict = (id: string) => {
    const loc = TELANGANA_LOCATIONS.find((l) => l.id === id);
    if (!loc) return;
    setPlace({
      name: language === 'hi' ? loc.hi : language === 'te' ? loc.te : loc.name,
      subtitle: 'Telangana, India',
      lat: loc.lat,
      lon: loc.lon,
    });
    setSearchResults([]);
    setSearchMsg(null);
  };

  return (
    <section className="mod-page">
      <div className="container">
        <div className="mod-header">
          <div className="mod-title-row">
            <span className="mod-icon-badge" aria-hidden="true">
              <CloudSun size={24} />
            </span>
            <div>
              <h1 className="mod-title">{copy.title}</h1>
              <p className="mod-subtitle">{copy.subtitle}</p>
            </div>
          </div>

          <button
            type="button"
            className="btn btn-secondary mod-btn-sm"
            onClick={() => void loadWeather(place)}
            disabled={loading}
          >
            <RefreshCw size={15} />
            {copy.refreshBtn}
          </button>
        </div>

        {/* Location Search + Telangana Quick Picker */}
        <div className="mod-filter-bar">
          <form className="mod-search-row" onSubmit={(e) => void handleSearchSubmit(e)}>
            <div className="mod-search-input-wrap">
              <Search size={17} className="mod-search-icon" aria-hidden="true" />
              <input
                type="search"
                className="mod-input with-icon"
                placeholder={copy.searchPlaceholder}
                aria-label="Search location"
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
              />
            </div>
            <button type="submit" className="btn btn-primary mod-btn-sm" disabled={searching}>
              {searching ? copy.searching : copy.searchBtn}
            </button>
          </form>

          {searchMsg && (
            <p className="mod-meta-line" style={{ margin: '0.5rem 0 0' }}>
              {searchMsg}
            </p>
          )}

          {searchResults.length > 0 && (
            <div
              role="listbox"
              aria-label="Location search results"
              style={{
                display: 'flex',
                flexWrap: 'wrap',
                gap: '0.45rem',
                marginTop: '0.65rem',
              }}
            >
              {searchResults.map((res) => (
                <button
                  key={res.id}
                  type="button"
                  className="mod-chip"
                  onClick={() => selectGeocoded(res)}
                >
                  <MapPin size={12} style={{ marginRight: 4, verticalAlign: 'middle' }} />
                  {res.name}
                  {res.admin1 ? `, ${res.admin1}` : ''}
                </button>
              ))}
            </div>
          )}

          <div className="mod-filter-chips">
            <span className="mod-meta-line" style={{ fontWeight: 700, color: 'var(--green-dark)' }}>
              {copy.quickDistricts}
            </span>
            {TELANGANA_LOCATIONS.map((loc) => {
              const label = language === 'hi' ? loc.hi : language === 'te' ? loc.te : loc.name;
              const isSelected =
                Math.abs(place.lat - loc.lat) < 0.01 && Math.abs(place.lon - loc.lon) < 0.01;
              return (
                <button
                  key={loc.id}
                  type="button"
                  className={`mod-chip ${isSelected ? 'active' : ''}`}
                  onClick={() => selectTelanganaDistrict(loc.id)}
                >
                  {label}
                </button>
              );
            })}
          </div>
        </div>

        {/* Loading / Error */}
        {loading ? (
          <div className="mod-empty">{copy.loading}</div>
        ) : error || !weather ? (
          <div className="mod-banner mod-banner-danger" role="alert">
            <AlertCircle size={19} style={{ flexShrink: 0, marginTop: 2 }} />
            <div style={{ flex: 1 }}>
              <strong>{copy.errorTitle}</strong>
              <p style={{ margin: '0.2rem 0 0' }}>{copy.errorBody}</p>
            </div>
            <button
              type="button"
              className="btn btn-secondary mod-btn-sm"
              onClick={() => void loadWeather(place)}
            >
              {copy.retryBtn}
            </button>
          </div>
        ) : (
          <>
            {/* Current Weather Summary Card */}
            <div
              className="mod-section-card"
              style={{
                background: 'linear-gradient(135deg, #eef6fa 0%, #e7f3e8 100%)',
                borderColor: '#cfe3d4',
                marginTop: 0,
              }}
            >
              <div
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  gap: '1rem',
                  flexWrap: 'wrap',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
                  <WeatherIcon code={weather.weatherCode} size={58} />
                  <div>
                    <div
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        gap: '0.35rem',
                        fontSize: '0.9rem',
                        fontWeight: 700,
                        color: 'var(--green-dark)',
                      }}
                    >
                      <MapPin size={15} aria-hidden="true" />
                      {place.name}
                      {place.subtitle ? ` (${place.subtitle})` : ''}
                    </div>
                    <div
                      style={{
                        fontSize: '2.6rem',
                        fontWeight: 800,
                        lineHeight: 1.05,
                        color: '#143d1b',
                      }}
                    >
                      {weather.currentTemp}°C
                    </div>
                    <div style={{ fontSize: '0.94rem', color: 'var(--text-secondary)', fontWeight: 600 }}>
                      {describeWeatherCode(weather.weatherCode, language)}
                    </div>
                  </div>
                </div>

                <div style={{ textAlign: 'right' }}>
                  <div className="mod-meta-line">
                    <strong>{copy.todayRange}:</strong>{' '}
                    {weather.todayMax !== null ? `${copy.max} ${weather.todayMax}°C` : copy.na} /{' '}
                    {weather.todayMin !== null ? `${copy.min} ${weather.todayMin}°C` : copy.na}
                  </div>
                  <div className="mod-meta-line" style={{ marginTop: '0.25rem' }}>
                    <strong>{copy.lastUpdated}:</strong> {weather.updatedAt}
                  </div>
                </div>
              </div>

              <div
                style={{
                  display: 'grid',
                  gridTemplateColumns: 'repeat(auto-fit, minmax(145px, 1fr))',
                  gap: '0.75rem',
                  marginTop: '1.1rem',
                }}
              >
                <div className="mod-summary-card">
                  <div className="mod-summary-label" style={{ display: 'flex', gap: 5, alignItems: 'center' }}>
                    <Thermometer size={14} color="#dc2626" /> {copy.feelsLike}
                  </div>
                  <div className="mod-summary-value" style={{ fontSize: '1.35rem' }}>
                    {weather.feelsLike !== null ? `${weather.feelsLike}°C` : copy.na}
                  </div>
                </div>
                <div className="mod-summary-card">
                  <div className="mod-summary-label" style={{ display: 'flex', gap: 5, alignItems: 'center' }}>
                    <Droplets size={14} color="#0284c7" /> {copy.humidity}
                  </div>
                  <div className="mod-summary-value" style={{ fontSize: '1.35rem' }}>
                    {weather.humidity !== null ? `${weather.humidity}%` : copy.na}
                  </div>
                </div>
                <div className="mod-summary-card">
                  <div className="mod-summary-label" style={{ display: 'flex', gap: 5, alignItems: 'center' }}>
                    <Wind size={14} color="#15803d" /> {copy.wind}
                  </div>
                  <div className="mod-summary-value" style={{ fontSize: '1.35rem' }}>
                    {weather.windSpeed !== null ? `${weather.windSpeed} km/h` : copy.na}
                  </div>
                  <div className="mod-summary-unit" style={{ display: 'flex', gap: 4, alignItems: 'center' }}>
                    <Compass size={12} /> {windDirectionLabel(weather.windDirection)}
                    {weather.windDirection !== null ? ` (${weather.windDirection}°)` : ''}
                  </div>
                </div>
                <div className="mod-summary-card">
                  <div className="mod-summary-label" style={{ display: 'flex', gap: 5, alignItems: 'center' }}>
                    <CloudRain size={14} color="#0284c7" /> {copy.rainfall}
                  </div>
                  <div className="mod-summary-value" style={{ fontSize: '1.35rem' }}>
                    {weather.precipitation !== null ? `${weather.precipitation} mm` : copy.na}
                  </div>
                  <div className="mod-summary-unit">
                    {copy.rainProb}:{' '}
                    {weather.rainProbability !== null ? `${weather.rainProbability}%` : copy.na}
                  </div>
                </div>
              </div>
            </div>

            {/* Hourly Forecast (Next 24 Hours) */}
            <div className="mod-section-card">
              <div className="mod-section-head">
                <h2>{copy.hourlyHeading}</h2>
              </div>
              <div
                style={{
                  display: 'flex',
                  gap: '0.65rem',
                  overflowX: 'auto',
                  paddingBottom: '0.4rem',
                }}
              >
                {weather.hourly.map((h) => (
                  <div
                    key={h.time}
                    style={{
                      minWidth: 88,
                      padding: '0.65rem 0.55rem',
                      borderRadius: 12,
                      border: '1px solid var(--border-subtle)',
                      background: '#f8fbf8',
                      textAlign: 'center',
                      flexShrink: 0,
                    }}
                  >
                    <div className="mod-meta-line" style={{ fontWeight: 700 }}>
                      {h.time.slice(11, 16) || h.time}
                    </div>
                    <div style={{ margin: '0.35rem 0' }}>
                      <WeatherIcon code={h.weatherCode} size={24} />
                    </div>
                    <div style={{ fontWeight: 800, color: 'var(--green-dark)' }}>{h.temp}°C</div>
                    <div className="mod-meta-line" style={{ color: '#0284c7' }}>
                      <Droplets size={11} style={{ verticalAlign: 'middle' }} />{' '}
                      {h.rainProbability !== null ? `${h.rainProbability}%` : copy.na}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* 7-Day Forecast */}
            <div className="mod-section-card">
              <div className="mod-section-head">
                <h2>{copy.dailyHeading}</h2>
              </div>
              <div className="mod-table-wrap">
                <table className="mod-table">
                  <thead>
                    <tr>
                      <th>Date</th>
                      <th>Condition</th>
                      <th>{copy.max}</th>
                      <th>{copy.min}</th>
                      <th>{copy.rainProb}</th>
                      <th>{copy.rainfall}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {weather.daily.map((d) => (
                      <tr key={d.date}>
                        <td><strong>{d.date}</strong></td>
                        <td style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                          <WeatherIcon code={d.weatherCode} size={20} />
                          {describeWeatherCode(d.weatherCode, language)}
                        </td>
                        <td><strong>{d.maxTemp}°C</strong></td>
                        <td>{d.minTemp}°C</td>
                        <td>{d.rainProbability !== null ? `${d.rainProbability}%` : copy.na}</td>
                        <td>{d.rainSum !== null ? `${d.rainSum} mm` : copy.na}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Farmer-Friendly General Precautions */}
            <div className="mod-section-card">
              <div className="mod-section-head">
                <h2>{copy.precautionsHeading}</h2>
              </div>
              <div
                style={{
                  display: 'grid',
                  gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
                  gap: '0.85rem',
                }}
              >
                <div className="mod-benefit-box">
                  <strong>{copy.rainTipTitle}</strong>
                  {copy.rainTipBody}
                </div>
                <div className="mod-benefit-box">
                  <strong>{copy.humidityTipTitle}</strong>
                  {copy.humidityTipBody}
                </div>
                <div className="mod-benefit-box">
                  <strong>{copy.heatTipTitle}</strong>
                  {copy.heatTipBody}
                </div>
                <div className="mod-benefit-box">
                  <strong>{copy.windTipTitle}</strong>
                  {copy.windTipBody}
                </div>
              </div>
              <p className="mod-meta-line" style={{ marginTop: '0.75rem' }}>
                {copy.precautionsDisclaimer}
              </p>
            </div>
          </>
        )}

        <p className="mod-disclaimer">
          {copy.attribution}{' '}
          <a href="https://open-meteo.com/" target="_blank" rel="noreferrer">
            https://open-meteo.com/
          </a>
        </p>
      </div>
    </section>
  );
}
