import { useCallback, useEffect, useState } from 'react';
import {
  ArrowDown,
  ArrowRight,
  ArrowUp,
  BarChart3,
  Brain,
  Calculator,
  CalendarDays,
  CloudSun,
  Droplets,
  Equal,
  Landmark,
  Languages,
  MapPin,
  ScanLine,
  ShieldCheck,
  Thermometer,
  Zap,
} from 'lucide-react';
import { Link, useLocation } from 'react-router-dom';
import farmerHeroBanner from '../assets/detect-farmer-banner.jpg';
import { type DashboardToolModal } from '../components/AppLayout';
import { useLanguage } from '../context/LanguageContext';
import { fetchMarketPrices } from '../services/apiClient';
import {
  describeWeatherCode,
  fetchOpenMeteoWeather,
  TELANGANA_LOCATIONS,
  type LiveWeatherData,
} from '../services/weatherClient';
import type { LanguageCode } from '../types/api';
import type { MarketPricesData } from '../types/market';
import '../styles/modules.css';
import '../styles/dashboard.css';

interface HomeCopy {
  heroTitle: string;
  pill1: string;
  pill2: string;
  pill3: string;
  quickServices: string;
  srvDetect: string;
  srvSchemes: string;
  srvMarket: string;
  srvWeather: string;
  srvCalendar: string;
  srvCalc: string;
  weatherTitle: string;
  weatherRegion: string;
  maxLabel: string;
  minLabel: string;
  rainLabel: string;
  weatherLoading: string;
  weatherUnavailable: string;
  marketTitle: string;
  minPrice: string;
  modalPrice: string;
  maxPrice: string;
  unitShort: string;
  latestUpdate: string;
  viewDetails: string;
  marketLoading: string;
  marketNoData: string;
  marketRateLimited: string;
  notAvailable: string;
}

const HOME_COPY: Record<LanguageCode, HomeCopy> = {
  en: {
    heroTitle: 'Smart Farming Guidance for Your Tomato Crop with KisanAI',
    pill1: 'AI-based disease detection',
    pill2: 'Trusted farming guidance',
    pill3: '3 Languages (తెలుగు | हिंदी | English)',
    quickServices: 'Quick Services',
    srvDetect: 'Disease Detection',
    srvSchemes: 'Government Schemes',
    srvMarket: 'Market Prices',
    srvWeather: 'Weather Information',
    srvCalendar: 'Farming Calendar',
    srvCalc: 'Farming Calculator',
    weatherTitle: "Today's Weather",
    weatherRegion: 'Telangana',
    maxLabel: 'Max',
    minLabel: 'Min',
    rainLabel: 'Rain',
    weatherLoading: 'Loading live weather...',
    weatherUnavailable: 'Live weather data is currently unavailable. Please try again shortly.',
    marketTitle: 'Tomato Market Price — Telangana',
    minPrice: 'Min Price',
    modalPrice: 'Modal Price',
    maxPrice: 'Max Price',
    unitShort: 'Quintal',
    latestUpdate: 'Reporting Date',
    viewDetails: 'View all market prices',
    marketLoading: 'Loading official mandi prices...',
    marketNoData: 'No genuine Telangana tomato records are currently available from data.gov.in.',
    marketRateLimited: 'data.gov.in temporarily rate-limited requests (HTTP 429). Retry shortly.',
    notAvailable: 'N/A',
  },
  hi: {
    heroTitle: 'KisanAI के साथ आपकी टमाटर फसल के लिए स्मार्ट कृषि मार्गदर्शन',
    pill1: 'AI-आधारित रोग पहचान',
    pill2: 'विश्वसनीय कृषि सलाह',
    pill3: '3 भाषाएं (తెలుగు | हिंदी | English)',
    quickServices: 'त्वरित सेवाएं',
    srvDetect: 'रोग पहचान',
    srvSchemes: 'सरकारी योजनाएं',
    srvMarket: 'मंडी भाव',
    srvWeather: 'मौसम जानकारी',
    srvCalendar: 'फसल कैलेंडर',
    srvCalc: 'खेती कैलकुलेटर',
    weatherTitle: 'आज का मौसम',
    weatherRegion: 'तेलंगाना',
    maxLabel: 'अधिकतम',
    minLabel: 'न्यूनतम',
    rainLabel: 'वर्षा',
    weatherLoading: 'ताज़ा मौसम जानकारी लोड हो रही है...',
    weatherUnavailable: 'वर्तमान में लाइव मौसम डेटा उपलब्ध नहीं है। कृपया थोड़ी देर बाद प्रयास करें।',
    marketTitle: 'टमाटर मंडी भाव — तेलंगाना',
    minPrice: 'न्यूनतम भाव',
    modalPrice: 'मॉडल भाव',
    maxPrice: 'अधिकतम भाव',
    unitShort: 'क्विंटल',
    latestUpdate: 'रिपोर्टिंग तिथि',
    viewDetails: 'सभी मंडी भाव देखें',
    marketLoading: 'आधिकारिक मंडी भाव लोड हो रहे हैं...',
    marketNoData: 'data.gov.in से वर्तमान में तेलंगाना टमाटर के कोई वास्तविक रिकॉर्ड उपलब्ध नहीं हैं।',
    marketRateLimited: 'data.gov.in की अनुरोध सीमा (HTTP 429) अस्थायी रूप से पूर्ण है। कृपया पुनः प्रयास करें।',
    notAvailable: 'उपलब्ध नहीं',
  },
  te: {
    heroTitle: 'KisanAI తో మీ టమాటా పంటకు స్మార్ట్ వ్యవసాయ మార్గదర్శనం',
    pill1: 'AI ఆధారిత వ్యాధి గుర్తింపు',
    pill2: 'నమ్మదగిన వ్యవసాయ సలహాలు',
    pill3: 'మూడు భాషల్లో (తెలుగు | हिंदी | English)',
    quickServices: 'త్వరిత సేవలు',
    srvDetect: 'వ్యాధి గుర్తింపు',
    srvSchemes: 'ప్రభుత్వ పథకాలు',
    srvMarket: 'మార్కెట్ ధరలు',
    srvWeather: 'వాతావరణ సమాచారం',
    srvCalendar: 'పంట క్యాలెండర్',
    srvCalc: 'వ్యయ-లాభ గణన',
    weatherTitle: 'ఈరోజు వాతావరణం',
    weatherRegion: 'తెలంగాణ',
    maxLabel: 'గరిష్టం',
    minLabel: 'కనిష్టం',
    rainLabel: 'వర్షం',
    weatherLoading: 'ప్రత్యక్ష వాతావరణ వివరాలు లోడ్ అవుతున్నాయి...',
    weatherUnavailable: 'ప్రస్తుతం ప్రత్యక్ష వాతావరణ సమాచారం అందుబాటులో లేదు. దయచేసి కొద్దిసేపటి తర్వాత ప్రయత్నించండి.',
    marketTitle: 'టమాటా మార్కెట్ ధర – తెలంగాణ',
    minPrice: 'కనిష్ట ధర',
    modalPrice: 'సగటు (మోడల్) ధర',
    maxPrice: 'గరిష్ట ధర',
    unitShort: 'క్వింటాల్',
    latestUpdate: 'తాజా నివేదిక తేదీ',
    viewDetails: 'పూర్తి వివరాలు చూడండి',
    marketLoading: 'అధికారిక మండి ధరలు లోడ్ అవుతున్నాయి...',
    marketNoData: 'data.gov.in నుండి ప్రస్తుతం తెలంగాణ టమాటా నిజమైన రికార్డులు అందుబాటులో లేవు.',
    marketRateLimited: 'data.gov.in తాత్కాలికంగా అభ్యర్థనలను పరిమితం చేసింది (HTTP 429). కాసేపటి తర్వాత చూడండి.',
    notAvailable: 'అందుబాటులో లేదు',
  },
};

function formatPrice(val: number | null | undefined, na: string): string {
  if (val === null || val === undefined || Number.isNaN(val)) return na;
  return `₹ ${val.toLocaleString('en-IN', { maximumFractionDigits: 0 })}`;
}

interface HomePageProps {
  onOpenModal?: (modal: DashboardToolModal) => void;
}

export function HomePage({ onOpenModal }: HomePageProps) {
  const { language } = useLanguage();
  const { hash } = useLocation();
  const copy = HOME_COPY[language];

  const [selectedLocId, setSelectedLocId] = useState(TELANGANA_LOCATIONS[0].id);
  const [weather, setWeather] = useState<LiveWeatherData | null>(null);
  const [weatherLoading, setWeatherLoading] = useState(true);
  const [weatherError, setWeatherError] = useState(false);

  const [market, setMarket] = useState<MarketPricesData | null>(null);
  const [marketLoading, setMarketLoading] = useState(true);

  const selectedLoc =
    TELANGANA_LOCATIONS.find((l) => l.id === selectedLocId) ?? TELANGANA_LOCATIONS[0];

  const loadWeather = useCallback(async () => {
    setWeatherLoading(true);
    setWeatherError(false);
    try {
      const data = await fetchOpenMeteoWeather(selectedLoc);
      setWeather(data);
    } catch {
      setWeather(null);
      setWeatherError(true);
    } finally {
      setWeatherLoading(false);
    }
  }, [selectedLoc]);

  useEffect(() => {
    void loadWeather();
  }, [loadWeather]);

  useEffect(() => {
    let active = true;
    setMarketLoading(true);
    fetchMarketPrices({ state: 'Telangana', commodity: 'Tomato', page_size: 25 })
      .then((data) => {
        if (active) setMarket(data);
      })
      .catch(() => {
        if (active) setMarket(null);
      })
      .finally(() => {
        if (active) setMarketLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (hash === '#weather-card') {
      const el = document.getElementById('weather-card');
      if (el && typeof el.scrollIntoView === 'function') {
        el.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }
    }
  }, [hash]);

  const scrollToWeather = () => {
    const el = document.getElementById('weather-card');
    if (el && typeof el.scrollIntoView === 'function') {
      el.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  };

  const locDisplayName =
    language === 'hi' ? selectedLoc.hi : language === 'te' ? selectedLoc.te : selectedLoc.name;

  return (
    <div>
      {/* Hero Banner */}
      <section className="dash-hero" aria-label="KisanAI hero overview">
        <img
          src={farmerHeroBanner}
          alt="Smiling Indian tomato farmer holding a smartphone amidst lush sunlit tomato plants"
          className="dash-hero-img"
        />
        <div className="dash-hero-overlay" aria-hidden="true" />
        <div className="dash-hero-content">
          <h2 className="dash-hero-heading">{copy.heroTitle}</h2>
          <div className="dash-hero-pills">
            <span className="dash-hero-pill">
              <span className="dash-hero-pill-icon" aria-hidden="true"><Brain size={19} /></span>
              <span>{copy.pill1}</span>
            </span>
            <span className="dash-hero-pill">
              <span className="dash-hero-pill-icon" aria-hidden="true"><ShieldCheck size={19} /></span>
              <span>{copy.pill2}</span>
            </span>
            <span className="dash-hero-pill">
              <span className="dash-hero-pill-icon" aria-hidden="true"><Languages size={19} /></span>
              <span>{copy.pill3}</span>
            </span>
          </div>
        </div>
      </section>

      {/* Quick Services (6 pastel cards in 1 row on desktop) */}
      <section aria-label={copy.quickServices}>
        <h2 className="dash-section-heading">
          <Zap size={21} color="#f59e0b" fill="#f59e0b" aria-hidden="true" />
          <span>{copy.quickServices}</span>
        </h2>
        <div className="dash-services-grid">
          <Link to="/detect" className="dash-service-card sc-green">
            <ScanLine size={42} strokeWidth={1.9} aria-hidden="true" />
            <p className="dash-service-title">{copy.srvDetect}</p>
            <span className="dash-service-arrow" aria-hidden="true"><ArrowRight size={14} /></span>
          </Link>

          <Link to="/schemes" className="dash-service-card sc-yellow">
            <Landmark size={42} strokeWidth={1.9} aria-hidden="true" />
            <p className="dash-service-title">{copy.srvSchemes}</p>
            <span className="dash-service-arrow" aria-hidden="true"><ArrowRight size={14} /></span>
          </Link>

          <Link to="/market-prices" className="dash-service-card sc-sage">
            <BarChart3 size={42} strokeWidth={2.1} aria-hidden="true" />
            <p className="dash-service-title">{copy.srvMarket}</p>
            <span className="dash-service-arrow" aria-hidden="true"><ArrowRight size={14} /></span>
          </Link>

          <button type="button" className="dash-service-card sc-blue" onClick={scrollToWeather}>
            <CloudSun size={42} strokeWidth={1.9} aria-hidden="true" />
            <p className="dash-service-title">{copy.srvWeather}</p>
            <span className="dash-service-arrow" aria-hidden="true"><ArrowRight size={14} /></span>
          </button>

          <Link to="/farming-calendar" className="dash-service-card sc-purple">
            <CalendarDays size={42} strokeWidth={1.9} aria-hidden="true" />
            <p className="dash-service-title">{copy.srvCalendar}</p>
            <span className="dash-service-arrow" aria-hidden="true"><ArrowRight size={14} /></span>
          </Link>

          <button
            type="button"
            className="dash-service-card sc-orange"
            onClick={() => onOpenModal?.('calculator')}
          >
            <Calculator size={42} strokeWidth={1.9} aria-hidden="true" />
            <p className="dash-service-title">{copy.srvCalc}</p>
            <span className="dash-service-arrow" aria-hidden="true"><ArrowRight size={14} /></span>
          </button>
        </div>
      </section>

      {/* Bottom 2-Column Row: Weather + Tomato Market Price */}
      <section className="dash-bottom-grid">
        {/* Weather Card (Live Open-Meteo API) */}
        <article id="weather-card" className="dash-weather-card">
          <div className="dash-card-header">
            <h2 className="dash-card-title">
              <CloudSun size={22} color="#f59e0b" aria-hidden="true" />
              <span>{copy.weatherTitle} – {copy.weatherRegion}</span>
            </h2>
            <div className="dash-loc-select-wrap">
              <MapPin size={14} aria-hidden="true" />
              <select
                aria-label="Weather location"
                className="dash-loc-select"
                value={selectedLocId}
                onChange={(e) => setSelectedLocId(e.target.value)}
              >
                {TELANGANA_LOCATIONS.map((loc) => (
                  <option key={loc.id} value={loc.id}>
                    {language === 'hi' ? loc.hi : language === 'te' ? loc.te : loc.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {weatherLoading ? (
            <div className="dash-muted-state">{copy.weatherLoading}</div>
          ) : weatherError || !weather ? (
            <div className="dash-muted-state">{copy.weatherUnavailable}</div>
          ) : (
            <div className="dash-weather-body">
              <div className="dash-temp-block">
                <CloudSun size={54} color="#2563eb" aria-hidden="true" />
                <div>
                  <div className="dash-temp-main">{weather.currentTemp}°C</div>
                  <div className="dash-temp-desc">
                    {locDisplayName} · {describeWeatherCode(weather.weatherCode, language)}
                  </div>
                </div>
              </div>

              <div className="dash-weather-metrics">
                <div>
                  <Thermometer size={18} color="#dc2626" aria-hidden="true" />
                  <div className="dash-w-metric-label">{copy.maxLabel}</div>
                  <div className="dash-w-metric-val">
                    {weather.maxTemp !== null ? `${weather.maxTemp}°C` : copy.notAvailable}
                  </div>
                </div>
                <div>
                  <Thermometer size={18} color="#2563eb" aria-hidden="true" />
                  <div className="dash-w-metric-label">{copy.minLabel}</div>
                  <div className="dash-w-metric-val">
                    {weather.minTemp !== null ? `${weather.minTemp}°C` : copy.notAvailable}
                  </div>
                </div>
                <div>
                  <Droplets size={18} color="#0284c7" aria-hidden="true" />
                  <div className="dash-w-metric-label">{copy.rainLabel}</div>
                  <div className="dash-w-metric-val">
                    {weather.rainProbability !== null
                      ? `${weather.rainProbability}%`
                      : weather.humidity !== null
                        ? `${weather.humidity}%`
                        : copy.notAvailable}
                  </div>
                </div>
              </div>
            </div>
          )}
        </article>

        {/* Market Price Card (Live data.gov.in Telangana Tomato API) */}
        <article className="dash-market-card">
          <div className="dash-card-header">
            <h2 className="dash-card-title">
              <span aria-hidden="true" style={{ fontSize: '1.35rem' }}>🍅</span>
              <span>{copy.marketTitle}</span>
            </h2>
          </div>

          {marketLoading ? (
            <div className="dash-muted-state">{copy.marketLoading}</div>
          ) : !market || market.status === 'rate_limited' ? (
            <div className="dash-muted-state">
              {market?.status === 'rate_limited' ? copy.marketRateLimited : copy.marketNoData}
            </div>
          ) : market.records.length === 0 ? (
            <div className="dash-muted-state">{copy.marketNoData}</div>
          ) : (
            <div className="dash-price-tiles">
              <div className="dash-price-tile dash-tile-min">
                <div className="dash-tile-label">
                  <ArrowDown size={13} color="#15803d" aria-hidden="true" />
                  {copy.minPrice}
                </div>
                <div className="dash-tile-value">
                  {formatPrice(market.summary.min_price, copy.notAvailable)}
                </div>
                <div className="dash-tile-unit">/ {copy.unitShort}</div>
              </div>
              <div className="dash-price-tile dash-tile-modal">
                <div className="dash-tile-label">
                  <Equal size={13} color="#b45309" aria-hidden="true" />
                  {copy.modalPrice}
                </div>
                <div className="dash-tile-value">
                  {formatPrice(market.summary.modal_price, copy.notAvailable)}
                </div>
                <div className="dash-tile-unit">/ {copy.unitShort}</div>
              </div>
              <div className="dash-price-tile dash-tile-max">
                <div className="dash-tile-label">
                  <ArrowUp size={13} color="#b91c1c" aria-hidden="true" />
                  {copy.maxPrice}
                </div>
                <div className="dash-tile-value">
                  {formatPrice(market.summary.max_price, copy.notAvailable)}
                </div>
                <div className="dash-tile-unit">/ {copy.unitShort}</div>
              </div>
            </div>
          )}

          <div className="dash-market-footer">
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: '0.35rem' }}>
              <CalendarDays size={15} aria-hidden="true" />
              {copy.latestUpdate}: {market?.summary.latest_arrival_date || copy.notAvailable}
            </span>
            <Link to="/market-prices" className="dash-market-link">
              {copy.viewDetails}
              <ArrowRight size={15} aria-hidden="true" />
            </Link>
          </div>
        </article>
      </section>
    </div>
  );
}
