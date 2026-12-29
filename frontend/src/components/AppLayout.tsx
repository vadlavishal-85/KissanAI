import { useState, type ReactNode } from 'react';
import {
  BarChart3,
  Bell,
  Calculator,
  CalendarDays,
  ChevronDown,
  CloudSun,
  Globe,
  Headphones,
  Home,
  Info,
  Landmark,
  Layers,
  LogOut,
  Menu,
  MessageSquareText,
  ScanLine,
  UserRound,
  X,
} from 'lucide-react';
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom';
import { useDemoAuth } from '../context/DemoAuthContext';
import { useLanguage } from '../context/LanguageContext';
import type { LanguageCode } from '../types/api';
import { KisanLogo } from './KisanLogo';
import '../styles/modules.css';
import '../styles/dashboard.css';

interface SidebarCopy {
  greeting: string;
  greetingSub: string;
  navDashboard: string;
  navDetect: string;
  navAsk: string;
  navSchemes: string;
  navMarket: string;
  navWeather: string;
  navCalendar: string;
  navSoil: string;
  navCalc: string;
  navExpert: string;
  navAbout: string;
  noAlerts: string;
  logout: string;
  calendarTitle: string;
  calendarNote: string;
  calcTitle: string;
  calcNote: string;
  calcAcres: string;
  calcYield: string;
  calcPrice: string;
  calcResult: string;
  soilTitle: string;
  soilNote: string;
  close: string;
  openMenu: string;
  closeMenu: string;
  footerCredit: string;
}

const SIDEBAR_COPY: Record<LanguageCode, SidebarCopy> = {
  en: {
    greeting: 'Welcome, Farmer Friends!',
    greetingSub: 'KisanAI is your smart, evidence-backed companion for tomato farming.',
    navDashboard: 'Dashboard',
    navDetect: 'Disease Detection',
    navAsk: 'Ask AI',
    navSchemes: 'Government Schemes',
    navMarket: 'Market Prices',
    navWeather: 'Weather',
    navCalendar: 'Farming Calendar',
    navSoil: 'Soil Health',
    navCalc: 'Profit Calculator',
    navExpert: 'Expert Advisory',
    navAbout: 'About & Help',
    noAlerts: 'No new alerts.',
    logout: 'Logout',
    calendarTitle: 'General Tomato Crop Stage Guide',
    calendarNote: 'Reference timeline only — always adapt irrigation and field care to your local soil, variety, and weather.',
    calcTitle: 'Simple Yield & Revenue Estimator',
    calcNote: 'Calculator uses only the numbers you enter. Not a market forecast or profit guarantee.',
    calcAcres: 'Farm Area (Acres)',
    calcYield: 'Expected Yield (Quintals / Acre)',
    calcPrice: 'Selling Price (₹ / Quintal)',
    calcResult: 'Estimated Gross Revenue',
    soilTitle: 'Soil Health Information',
    soilNote: 'Soil testing should be done through your nearest Krishi Vigyan Kendra or official Soil Health Card portal.',
    close: 'Close',
    openMenu: 'Open navigation menu',
    closeMenu: 'Close navigation menu',
    footerCredit: 'KisanAI · KLH University · AI & DS · Smart Agricultural Advisory',
  },
  hi: {
    greeting: 'नमस्ते किसान मित्रों!',
    greetingSub: 'KisanAI आपकी टमाटर फसल के लिए स्मार्ट, साक्ष्य-आधारित सहायक है।',
    navDashboard: 'डैशबोर्ड',
    navDetect: 'रोग पहचान',
    navAsk: 'AI से पूछें',
    navSchemes: 'सरकारी योजनाएं',
    navMarket: 'मंडी भाव',
    navWeather: 'मौसम जानकारी',
    navCalendar: 'फसल कैलेंडर',
    navSoil: 'मृदा स्वास्थ्य',
    navCalc: 'लाभ कैलकुलेटर',
    navExpert: 'विशेषज्ञ सलाह',
    navAbout: 'परिचय व सहायता',
    noAlerts: 'कोई नई सूचना नहीं है।',
    logout: 'लॉगआउट',
    calendarTitle: 'सामान्य टमाटर फसल चरण मार्गदर्शिका',
    calendarNote: 'यह केवल संदर्भ समय-सारणी है — स्थानीय मिट्टी, किस्म और मौसम के अनुसार देखभाल करें।',
    calcTitle: 'सरल उपज और आय अनुमानक',
    calcNote: 'यह केवल आपके द्वारा दर्ज संख्याओं की गणना है। यह बाजार पूर्वानुमान या लाभ की गारंटी नहीं है।',
    calcAcres: 'खेती क्षेत्र (एकड़)',
    calcYield: 'अनुमानित उपज (क्विंटल / एकड़)',
    calcPrice: 'बिक्री मूल्य (₹ / क्विंटल)',
    calcResult: 'अनुमानित कुल आय',
    soilTitle: 'मृदा स्वास्थ्य जानकारी',
    soilNote: 'मिट्टी की जांच निकटतम कृषि विज्ञान केंद्र या आधिकारिक Soil Health Card पोर्टल से कराएं।',
    close: 'बंद करें',
    openMenu: 'नेविगेशन मेनू खोलें',
    closeMenu: 'नेविगेशन मेनू बंद करें',
    footerCredit: 'KisanAI · KLH University · AI & DS · स्मार्ट कृषि सलाह',
  },
  te: {
    greeting: 'నమస్తే రైతు మిత్రులారా!',
    greetingSub: 'KisanAI మీ టమాటా పంటకు సమగ్ర, తెలివైన వ్యవసాయ సహాయకుడు.',
    navDashboard: 'డ్యాష్‌బోర్డ్',
    navDetect: 'వ్యాధి గుర్తింపు',
    navAsk: 'ప్రశ్న అడగండి',
    navSchemes: 'ప్రభుత్వ పథకాలు',
    navMarket: 'మార్కెట్ ధరలు',
    navWeather: 'వాతావరణ సమాచారం',
    navCalendar: 'పంట క్యాలెండర్',
    navSoil: 'మట్టి ఆరోగ్యం',
    navCalc: 'వ్యయ-లాభ గణన',
    navExpert: 'నిపుణుల సలహా',
    navAbout: 'సహాయం & సమాచారం',
    noAlerts: 'కొత్త సూచనలు లేవు.',
    logout: 'లాగౌట్',
    calendarTitle: 'సాధారణ టమాటా పంట దశల మార్గదర్శిని',
    calendarNote: 'ఇది సాధారణ సూచన మాత్రమే — స్థానిక మట్టి, రకం మరియు వాతావరణాన్ని బట్టి మార్చుకోండి.',
    calcTitle: 'సరళ దిగుబడి & ఆదాయ గణన యంత్రం',
    calcNote: 'ఇది మీరు నమోదు చేసిన సంఖ్యల ఆధారంగా మాత్రమే లెక్కిస్తుంది. ఇది మార్కెట్ హామీ కాదు.',
    calcAcres: 'సాగు విస్తీర్ణం (ఎకరాలు)',
    calcYield: 'అంచనా దిగుబడి (క్వింటాళ్లు / ఎకరం)',
    calcPrice: 'అమ్మకపు ధర (₹ / క్వింటాల్)',
    calcResult: 'అంచనా స్థూల ఆదాయం',
    soilTitle: 'మట్టి ఆరోగ్య సమాచారం',
    soilNote: 'మట్టి పరీక్షను మీ సమీప కృషి విజ్ఞాన కేంద్రం లేదా అధికారిక Soil Health Card పోర్టల్ ద్వారా చేయించుకోండి.',
    close: 'మూసివేయి',
    openMenu: 'మెనూ తెరవండి',
    closeMenu: 'మెనూ మూసివేయండి',
    footerCredit: 'KisanAI · KLH University · AI & DS · స్మార్ట్ వ్యవసాయ సలహా',
  },
};

export type DashboardToolModal = 'calendar' | 'calculator' | 'soil' | null;

interface AppLayoutProps {
  children: ReactNode;
  activeModal?: DashboardToolModal;
  onOpenModal?: (modal: DashboardToolModal) => void;
}

export function AppLayout({ children, activeModal: externalModal, onOpenModal }: AppLayoutProps) {
  const { language, setLanguage } = useLanguage();
  const { demoUser, logout } = useDemoAuth();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const copy = SIDEBAR_COPY[language];

  const [drawerOpen, setDrawerOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [localModal, setLocalModal] = useState<DashboardToolModal>(null);

  const [acres, setAcres] = useState('1');
  const [yieldPerAcre, setYieldPerAcre] = useState('80');
  const [pricePerQuintal, setPricePerQuintal] = useState('1500');

  const activeModal = externalModal !== undefined ? externalModal : localModal;
  const setActiveModal = (m: DashboardToolModal) => {
    if (onOpenModal) onOpenModal(m);
    else setLocalModal(m);
  };

  const isDashboard = pathname === '/' || pathname === '/dashboard';
  const isDetectOrResults = pathname === '/detect' || pathname === '/results';

  const handleLogout = () => {
    setProfileOpen(false);
    logout();
    navigate('/login', { replace: true });
  };

  const handleWeatherClick = () => {
    setDrawerOpen(false);
    if (isDashboard) {
      const el = document.getElementById('weather-card');
      if (el && typeof el.scrollIntoView === 'function') {
        el.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }
    } else {
      navigate('/dashboard#weather-card');
    }
  };

  const grossEstimate =
    Math.max(0, Number(acres) || 0) *
    Math.max(0, Number(yieldPerAcre) || 0) *
    Math.max(0, Number(pricePerQuintal) || 0);

  return (
    <div className="dash-shell">
      <div
        className={`dash-backdrop ${drawerOpen ? 'open' : ''}`}
        onClick={() => setDrawerOpen(false)}
        aria-hidden="true"
      />

      {/* Persistent Global Left Sidebar */}
      <aside className={`dash-sidebar ${drawerOpen ? 'open' : ''}`} aria-label="Main navigation">
        <Link to="/dashboard" className="dash-sidebar-logo" onClick={() => setDrawerOpen(false)}>
          <KisanLogo />
        </Link>

        <nav aria-label="Sidebar menu">
          <ul className="dash-nav-list">
            <li>
              <Link
                to="/dashboard"
                className={`dash-nav-item ${isDashboard ? 'active' : ''}`}
                aria-current={isDashboard ? 'page' : undefined}
                onClick={() => setDrawerOpen(false)}
              >
                <span className="dash-nav-icon" aria-hidden="true"><Home size={17} /></span>
                <span>{copy.navDashboard}</span>
              </Link>
            </li>
            <li>
              <Link
                to="/detect"
                className={`dash-nav-item ${isDetectOrResults ? 'active' : ''}`}
                aria-current={isDetectOrResults ? 'page' : undefined}
                onClick={() => setDrawerOpen(false)}
              >
                <span className="dash-nav-icon" aria-hidden="true"><ScanLine size={17} /></span>
                <span>{copy.navDetect}</span>
              </Link>
            </li>
            <li>
              <NavLink
                to="/ask"
                className={({ isActive }) => `dash-nav-item ${isActive ? 'active' : ''}`}
                onClick={() => setDrawerOpen(false)}
              >
                <span className="dash-nav-icon" aria-hidden="true"><MessageSquareText size={17} /></span>
                <span>{copy.navAsk}</span>
              </NavLink>
            </li>
            <li>
              <NavLink
                to="/schemes"
                className={({ isActive }) => `dash-nav-item ${isActive ? 'active' : ''}`}
                onClick={() => setDrawerOpen(false)}
              >
                <span className="dash-nav-icon" aria-hidden="true"><Landmark size={17} /></span>
                <span>{copy.navSchemes}</span>
              </NavLink>
            </li>
            <li>
              <NavLink
                to="/market-prices"
                className={({ isActive }) => `dash-nav-item ${isActive ? 'active' : ''}`}
                onClick={() => setDrawerOpen(false)}
              >
                <span className="dash-nav-icon" aria-hidden="true"><BarChart3 size={17} /></span>
                <span>{copy.navMarket}</span>
              </NavLink>
            </li>
            <li>
              <button type="button" className="dash-nav-item" onClick={handleWeatherClick}>
                <span className="dash-nav-icon" aria-hidden="true"><CloudSun size={17} /></span>
                <span>{copy.navWeather}</span>
              </button>
            </li>
            <li>
              <NavLink
                to="/farming-calendar"
                className={({ isActive }) => `dash-nav-item ${isActive ? 'active' : ''}`}
                onClick={() => setDrawerOpen(false)}
              >
                <span className="dash-nav-icon" aria-hidden="true"><CalendarDays size={17} /></span>
                <span>{copy.navCalendar}</span>
              </NavLink>
            </li>
            <li>
              <button
                type="button"
                className="dash-nav-item"
                onClick={() => {
                  setDrawerOpen(false);
                  setActiveModal('soil');
                }}
              >
                <span className="dash-nav-icon" aria-hidden="true"><Layers size={17} /></span>
                <span>{copy.navSoil}</span>
              </button>
            </li>
            <li>
              <button
                type="button"
                className="dash-nav-item"
                onClick={() => {
                  setDrawerOpen(false);
                  setActiveModal('calculator');
                }}
              >
                <span className="dash-nav-icon" aria-hidden="true"><Calculator size={17} /></span>
                <span>{copy.navCalc}</span>
              </button>
            </li>
            <li>
              <Link
                to="/ask"
                className="dash-nav-item"
                onClick={() => setDrawerOpen(false)}
              >
                <span className="dash-nav-icon" aria-hidden="true"><Headphones size={17} /></span>
                <span>{copy.navExpert}</span>
              </Link>
            </li>
          </ul>
        </nav>

        <div className="dash-sidebar-footer">
          <hr className="dash-sidebar-divider" />
          <NavLink
            to="/about"
            className={({ isActive }) => `dash-nav-item ${isActive ? 'active' : ''}`}
            onClick={() => setDrawerOpen(false)}
          >
            <span className="dash-nav-icon" aria-hidden="true"><Info size={17} /></span>
            <span>{copy.navAbout}</span>
          </NavLink>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="dash-main-wrap">
        <header className="dash-topbar">
          <div className="dash-topbar-left">
            <button
              type="button"
              className="dash-mobile-btn"
              aria-label={drawerOpen ? copy.closeMenu : copy.openMenu}
              aria-expanded={drawerOpen}
              onClick={() => setDrawerOpen((p) => !p)}
            >
              {drawerOpen ? <X size={20} /> : <Menu size={20} />}
            </button>
            {isDashboard ? (
              <div>
                <h1 className="dash-greeting-title">{copy.greeting}</h1>
                <p className="dash-greeting-sub">{copy.greetingSub}</p>
              </div>
            ) : (
              <div className="dash-subpage-crumb">
                <span className="dash-crumb-title">
                  {pathname === '/detect'
                    ? copy.navDetect
                    : pathname === '/results'
                      ? `${copy.navDetect} / Results`
                      : pathname === '/ask'
                        ? copy.navAsk
                        : pathname === '/schemes'
                          ? copy.navSchemes
                          : pathname === '/market-prices'
                            ? copy.navMarket
                            : pathname === '/farming-calendar'
                              ? copy.navCalendar
                              : copy.navAbout}
                </span>
              </div>
            )}
          </div>

          <div className="dash-topbar-right">
            <div className="dash-lang-pill-wrap">
              <Globe size={16} color="#1b6528" aria-hidden="true" />
              <select
                id="global-language-select"
                aria-label="Language"
                className="dash-lang-select"
                value={language}
                onChange={(e) => setLanguage(e.target.value as LanguageCode)}
              >
                <option value="en">English</option>
                <option value="hi">हिंदी (Hindi)</option>
                <option value="te">తెలుగు (Telugu)</option>
              </select>
            </div>

            <button
              type="button"
              className="dash-notif-btn"
              aria-label="Notifications"
              onClick={() => {
                setNotifOpen((p) => !p);
                setProfileOpen(false);
              }}
            >
              <Bell size={18} aria-hidden="true" />
              <span className="dash-notif-dot" aria-hidden="true" />
            </button>

            {notifOpen && (
              <div
                className="dash-dropdown"
                role="status"
                style={{ right: 120, fontSize: '0.84rem', color: '#4d6352' }}
              >
                {copy.noAlerts}
              </div>
            )}

            <button
              type="button"
              className="dash-profile-btn"
              aria-haspopup="menu"
              aria-expanded={profileOpen}
              onClick={() => {
                setProfileOpen((p) => !p);
                setNotifOpen(false);
              }}
            >
              <span className="dash-profile-avatar" aria-hidden="true">
                <UserRound size={17} />
              </span>
              <span className="dash-profile-text">
                <strong>{demoUser ? 'KisanAI Demo' : 'Farmer'}</strong>
                <span>{demoUser?.role || 'Farmer'}</span>
              </span>
              <ChevronDown size={15} aria-hidden="true" />
            </button>

            {profileOpen && (
              <div className="dash-dropdown" role="menu">
                {demoUser && (
                  <div
                    style={{
                      padding: '0.4rem 0.65rem 0.5rem',
                      borderBottom: '1px solid #e6efe7',
                      marginBottom: '0.35rem',
                      fontSize: '0.78rem',
                      color: '#4d6352',
                    }}
                  >
                    <strong style={{ display: 'block', color: '#144522' }}>{demoUser.name}</strong>
                    {demoUser.email}
                  </div>
                )}
                <button type="button" className="dash-dropdown-btn" onClick={handleLogout}>
                  <LogOut size={15} aria-hidden="true" />
                  {copy.logout}
                </button>
              </div>
            )}
          </div>
        </header>

        <main className="dash-content">{children}</main>

        <footer className="dash-footer">{copy.footerCredit}</footer>
      </div>

      {/* Shared Utility Modals (accessible from any page via sidebar) */}
      {activeModal && (
        <div
          className="mod-modal-backdrop"
          role="dialog"
          aria-modal="true"
          onClick={(e) => {
            if (e.target === e.currentTarget) setActiveModal(null);
          }}
        >
          <div className="mod-modal" style={{ maxWidth: 520 }}>
            <div className="mod-modal-head">
              <h3 style={{ margin: 0, color: '#144522' }}>
                {activeModal === 'calendar'
                  ? copy.calendarTitle
                  : activeModal === 'calculator'
                    ? copy.calcTitle
                    : copy.soilTitle}
              </h3>
              <button
                type="button"
                className="btn btn-secondary mod-btn-sm"
                aria-label={copy.close}
                onClick={() => setActiveModal(null)}
              >
                <X size={16} />
              </button>
            </div>

            {activeModal === 'calendar' && (
              <div>
                <p style={{ fontSize: '0.88rem', color: '#4d6352' }}>{copy.calendarNote}</p>
                <ul style={{ fontSize: '0.9rem', color: '#1b3520', lineHeight: 1.7 }}>
                  <li><strong>Days 1–25:</strong> Nursery / seedling care & hygiene</li>
                  <li><strong>Days 25–30:</strong> Transplanting & spacing</li>
                  <li><strong>Days 30–60:</strong> Vegetative growth & leaf scouting</li>
                  <li><strong>Days 60–90:</strong> Flowering & fruit set monitoring</li>
                  <li><strong>Days 90+:</strong> Staged harvesting & grading</li>
                </ul>
              </div>
            )}

            {activeModal === 'calculator' && (
              <div>
                <p style={{ fontSize: '0.85rem', color: '#4d6352' }}>{copy.calcNote}</p>
                <div style={{ display: 'grid', gap: '0.75rem', marginTop: '0.75rem' }}>
                  <label style={{ fontSize: '0.85rem', fontWeight: 600 }}>
                    {copy.calcAcres}
                    <input
                      type="number"
                      min="0"
                      step="0.5"
                      className="mod-input"
                      value={acres}
                      onChange={(e) => setAcres(e.target.value)}
                    />
                  </label>
                  <label style={{ fontSize: '0.85rem', fontWeight: 600 }}>
                    {copy.calcYield}
                    <input
                      type="number"
                      min="0"
                      className="mod-input"
                      value={yieldPerAcre}
                      onChange={(e) => setYieldPerAcre(e.target.value)}
                    />
                  </label>
                  <label style={{ fontSize: '0.85rem', fontWeight: 600 }}>
                    {copy.calcPrice}
                    <input
                      type="number"
                      min="0"
                      className="mod-input"
                      value={pricePerQuintal}
                      onChange={(e) => setPricePerQuintal(e.target.value)}
                    />
                  </label>
                  <div
                    style={{
                      background: '#eef7ef',
                      border: '1px solid #cce6d2',
                      borderRadius: 12,
                      padding: '0.85rem 1rem',
                      marginTop: '0.25rem',
                    }}
                  >
                    <div style={{ fontSize: '0.78rem', fontWeight: 700, color: '#216e41' }}>
                      {copy.calcResult}
                    </div>
                    <div style={{ fontSize: '1.5rem', fontWeight: 800, color: '#144522' }}>
                      ₹ {grossEstimate.toLocaleString('en-IN', { maximumFractionDigits: 0 })}
                    </div>
                  </div>
                </div>
              </div>
            )}

            {activeModal === 'soil' && (
              <div>
                <p style={{ fontSize: '0.9rem', color: '#4d6352' }}>{copy.soilNote}</p>
                <a
                  href="https://soilhealth.dac.gov.in/"
                  target="_blank"
                  rel="noreferrer"
                  className="btn btn-primary mod-btn-sm"
                >
                  Open Soil Health Card Portal
                </a>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
