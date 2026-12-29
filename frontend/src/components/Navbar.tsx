import { useState } from 'react';
import { Bell, Leaf, LogOut, Menu, UserRound, X } from 'lucide-react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import { useDemoAuth } from '../context/DemoAuthContext';
import { useLanguage } from '../context/LanguageContext';
import { LanguageSelector } from './LanguageSelector';

export function Navbar() {
  const { t } = useLanguage();
  const { demoUser, logout } = useDemoAuth();
  const navigate = useNavigate();
  const [menuOpen, setMenuOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);

  const closeMenu = () => setMenuOpen(false);
  const handleLogout = () => {
    closeMenu();
    logout();
    navigate('/login', { replace: true });
  };

  return (
    <header className="navbar">
      <div className="container navbar-inner">
        <Link to="/" className="brand" onClick={closeMenu}>
          <span className="brand-mark" aria-hidden="true">
            <Leaf size={22} />
          </span>
          <span>
            <span className="brand-name" style={{ display: 'block' }}>
              KisanAI
            </span>
            <span className="brand-sub" style={{ display: 'block' }}>
              {t.brandSubtitle}
            </span>
          </span>
        </Link>

        <nav className="nav-right" aria-label="Main navigation">
          <ul className={`nav-links ${menuOpen ? 'open' : ''}`}>
            <li>
              <NavLink to="/dashboard" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`} onClick={closeMenu}>
                {t.navHome}
              </NavLink>
            </li>
            <li>
              <NavLink to="/detect" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`} onClick={closeMenu}>
                {t.navDetect}
              </NavLink>
            </li>
            <li>
              <NavLink to="/results" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`} onClick={closeMenu}>
                {t.navResults}
              </NavLink>
            </li>
            <li>
              <NavLink to="/ask" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`} onClick={closeMenu}>
                {t.navAsk}
              </NavLink>
            </li>
            <li>
              <NavLink to="/schemes" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`} onClick={closeMenu}>
                {t.navSchemes}
              </NavLink>
            </li>
            <li>
              <NavLink to="/market-prices" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`} onClick={closeMenu}>
                {t.navMarketPrices}
              </NavLink>
            </li>
            <li>
              <NavLink to="/about" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`} onClick={closeMenu}>
                {t.navAbout}
              </NavLink>
            </li>
          </ul>

          <LanguageSelector id="navbar-language-select" />

          {demoUser && (
            <div className="navbar-user-group">
              <button
                type="button"
                className="navbar-notif-btn"
                aria-label="Notifications"
                title="No new alerts"
                onClick={() => setNotifOpen((prev) => !prev)}
                style={{
                  width: 34,
                  height: 34,
                  borderRadius: '50%',
                  border: '1px solid var(--border-subtle)',
                  background: '#ffffff',
                  color: 'var(--green-dark)',
                  display: 'inline-flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  cursor: 'pointer',
                }}
              >
                <Bell size={16} aria-hidden="true" />
              </button>
              {notifOpen && (
                <div
                  role="status"
                  style={{
                    position: 'absolute',
                    right: 0,
                    top: '42px',
                    width: '210px',
                    padding: '0.6rem 0.75rem',
                    borderRadius: '10px',
                    border: '1px solid var(--border-subtle)',
                    background: '#ffffff',
                    boxShadow: '0 8px 22px rgba(15, 70, 20, 0.12)',
                    fontSize: '0.78rem',
                    color: 'var(--text-secondary)',
                    zIndex: 60,
                  }}
                >
                  No new alerts.
                </div>
              )}
              <div
                className="navbar-demo-chip"
                title={`${demoUser.name} (${demoUser.email}) — ${demoUser.accountType}`}
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '0.4rem',
                  padding: '0.2rem 0.55rem 0.2rem 0.25rem',
                  borderRadius: '999px',
                  border: '1px solid var(--border-subtle)',
                  background: '#f6fbf5',
                  fontSize: '0.74rem',
                  lineHeight: 1.15,
                  color: 'var(--green-dark)',
                  whiteSpace: 'nowrap',
                }}
              >
                <span
                  style={{
                    width: 26,
                    height: 26,
                    borderRadius: '50%',
                    background: '#dff1dd',
                    color: '#126d0c',
                    display: 'inline-flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                  }}
                  aria-hidden="true"
                >
                  <UserRound size={14} />
                </span>
                <span>
                  <strong style={{ display: 'block', fontSize: '0.74rem' }}>KisanAI Demo</strong>
                  <span style={{ color: 'var(--text-muted)', fontSize: '0.68rem' }}>{demoUser.role}</span>
                </span>
              </div>
              <button
                type="button"
                className="btn btn-secondary"
                style={{ padding: '0.38rem 0.72rem', fontSize: '0.8rem', whiteSpace: 'nowrap' }}
                title="Logout of local demo session"
                onClick={handleLogout}
              >
                <LogOut size={14} aria-hidden="true" />
                {t.navLogout}
              </button>
            </div>
          )}

          <button
            type="button"
            className="mobile-menu-btn"
            aria-label={menuOpen ? 'Close menu' : 'Open menu'}
            aria-expanded={menuOpen}
            onClick={() => setMenuOpen((prev) => !prev)}
          >
            {menuOpen ? <X size={20} /> : <Menu size={20} />}
          </button>
        </nav>
      </div>
    </header>
  );
}
