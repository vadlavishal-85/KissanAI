import { Eye, EyeOff, Info, Lock, LogIn, Mail, UserCheck, UserPlus } from 'lucide-react';
import { type FormEvent, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import farmerHero from '../assets/farmer-login-hero.jpg';
import { KisanLogo } from '../components/KisanLogo';
import { useDemoAuth } from '../context/DemoAuthContext';
import '../styles/login.css';

type LoginNotice =
  | { kind: 'auth_unavailable'; text: string }
  | { kind: 'forgot_unavailable'; text: string }
  | { kind: 'register_unavailable'; text: string }
  | null;

interface FieldErrors {
  identifier?: string;
  password?: string;
}

function HeadingUsersIcon() {
  return (
    <svg
      className="login-user-heading-icon"
      viewBox="0 0 48 48"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
    >
      <circle cx="20" cy="15" r="7.2" stroke="currentColor" strokeWidth="2.8" />
      <path
        d="M7.5 39C7.5 31.8 13.1 26.8 20 26.8C26.9 26.8 32.5 31.8 32.5 39C32.5 40 31.7 40.8 30.7 40.8H9.3C8.3 40.8 7.5 40 7.5 39Z"
        stroke="currentColor"
        strokeWidth="2.8"
        strokeLinejoin="round"
      />
      <path
        d="M31 12.2C34.2 12.7 36.6 15.4 36.6 18.8C36.6 22.1 34.3 24.8 31.2 25.3"
        stroke="currentColor"
        strokeWidth="2.6"
        strokeLinecap="round"
      />
      <path
        d="M34.2 28.4C38.6 29.8 41.5 33.6 41.5 38.2C41.5 39.2 40.7 40 39.7 40H36.6"
        stroke="currentColor"
        strokeWidth="2.6"
        strokeLinecap="round"
      />
    </svg>
  );
}

export function LoginPage() {
  const navigate = useNavigate();
  const { isDemoModeAllowed, loginAsDemo } = useDemoAuth();
  const [identifier, setIdentifier] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [rememberMe, setRememberMe] = useState(false);
  const [errors, setErrors] = useState<FieldErrors>({});
  const [notice, setNotice] = useState<LoginNotice>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const validate = (): FieldErrors => {
    const next: FieldErrors = {};
    const trimmed = identifier.trim();

    if (!trimmed) {
      next.identifier = 'Please enter your email or username.';
    } else if (trimmed.includes('@')) {
      const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
      if (!emailPattern.test(trimmed)) {
        next.identifier = 'Please enter a valid email address.';
      }
    } else if (trimmed.length < 3) {
      next.identifier = 'Username must be at least 3 characters.';
    }

    if (!password) {
      next.password = 'Please enter your password.';
    } else if (password.length < 6) {
      next.password = 'Password must be at least 6 characters.';
    }

    return next;
  };

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const validationErrors = validate();
    setErrors(validationErrors);

    if (Object.keys(validationErrors).length > 0) {
      setNotice(null);
      return;
    }

    // No backend authentication endpoint exists in KisanAI yet.
    // Never simulate a successful login or store hardcoded credentials.
    setIsSubmitting(true);
    setNotice({
      kind: 'auth_unavailable',
      text: 'Farmer login is not yet available because the backend authentication service has not been implemented. No credentials were sent or stored.',
    });
    setIsSubmitting(false);
  };

  const handleForgotPassword = () => {
    setErrors({});
    setNotice({
      kind: 'forgot_unavailable',
      text: 'Password reset is not implemented yet because no authentication backend is available.',
    });
  };

  const handleCreateAccount = () => {
    setErrors({});
    setNotice({
      kind: 'register_unavailable',
      text: 'Account registration is not implemented yet. No backend registration endpoint exists.',
    });
  };

  return (
    <main className="login-viewport">
      {/* LEFT: Full-Height Realistic Indian Farmer Photograph */}
      <section className="login-photo-panel" aria-label="Indian farmer in a healthy tomato field">
        <img
          src={farmerHero}
          alt="Smiling Indian farmer holding a ripe red tomato among healthy green tomato plants"
          className="login-farmer-img"
        />

        {/* Desktop Curved Green Divider */}
        <div className="login-curve-divider" aria-hidden="true">
          <svg viewBox="0 0 140 1000" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">
            {/* Soft outer lime accent crescent widening toward bottom-left */}
            <path
              d="M28 0 C82 175, 100 325, 68 515 C36 705, 18 855, 138 1000 L140 1000 L140 0 Z"
              fill="#72cf44"
              opacity="0.32"
            />
            {/* Main crisp green S-curve ribbon */}
            <path
              d="M20 0 C74 180, 92 330, 60 518 C28 708, 10 858, 98 1000 L140 1000 L140 0 Z"
              fill="#2f9f22"
            />
            {/* Brighter leaf-green inner edge highlight sweeping cleanly at bottom */}
            <path
              d="M36 0 C89 182, 105 332, 74 519 C43 709, 28 856, 114 1000 L140 1000 L140 0 Z"
              fill="#7de04e"
            />
            {/* Seamless white right-panel fill */}
            <path
              d="M44 0 C95 182, 110 334, 79 521 C49 710, 42 862, 136 1000 L140 1000 L140 0 Z"
              fill="#ffffff"
            />
          </svg>
        </div>

        {/* Mobile Curved Horizontal Divider */}
        <div className="login-curve-divider-mobile" aria-hidden="true">
          <svg viewBox="0 0 500 50" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">
            <path d="M0 10 Q250 54 500 10 L500 50 L0 50 Z" fill="#2f9f22" />
            <path d="M0 18 Q250 58 500 18 L500 50 L0 50 Z" fill="#7be04c" />
            <path d="M0 24 Q250 62 500 24 L500 50 L0 50 Z" fill="#ffffff" />
          </svg>
        </div>
      </section>

      {/* RIGHT: Branding + Login Card */}
      <section className="login-form-panel">
        {/* Subtle top-right botanical leaf cluster */}
        <svg
          className="login-corner-leaves"
          viewBox="0 0 180 155"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
          aria-hidden="true"
        >
          <path d="M122 -6 C112 22, 92 38, 62 42 C72 18, 92 0, 122 -6 Z" fill="#79c74d" opacity="0.65" />
          <path d="M158 6 C140 36, 112 52, 82 58 C92 32, 122 10, 158 6 Z" fill="#63ba38" opacity="0.72" />
          <path d="M188 30 C166 54, 140 68, 114 70 C124 48, 152 28, 188 30 Z" fill="#82cf58" opacity="0.6" />
          <path d="M182 -4 C172 42, 152 78, 122 106 C114 70, 140 24, 182 -4 Z" fill="#59b02e" opacity="0.52" />
          <path d="M140 42 L106 80" stroke="#469620" strokeWidth="1.5" opacity="0.4" />
        </svg>

        {/* Subtle bottom-right light-green wave */}
        <svg
          className="login-bottom-wave"
          viewBox="0 0 700 220"
          preserveAspectRatio="none"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
          aria-hidden="true"
        >
          <path
            d="M0 198 C160 220, 390 195, 700 40 L700 220 L0 220 Z"
            fill="#d9f2cf"
            opacity="0.75"
          />
          <path
            d="M120 220 C310 212, 500 182, 700 92 L700 220 Z"
            fill="#c3ebb5"
            opacity="0.55"
          />
        </svg>

        <div className="login-right-inner">
          {/* KisanAI Branding */}
          <header className="login-brand-block">
            <div className="login-brand-row" style={{ justifyContent: 'center' }}>
              <KisanLogo />
              <h1
                style={{
                  position: 'absolute',
                  width: 1,
                  height: 1,
                  overflow: 'hidden',
                  clip: 'rect(0, 0, 0, 0)',
                  whiteSpace: 'nowrap',
                }}
              >
                KisanAI
              </h1>
            </div>
            <p className="login-brand-subtitle" style={{ marginTop: '0.2rem' }}>
              Smart Tomato Disease Detection &amp;
              <br />
              Agricultural Advisory
            </p>
          </header>

          {/* Login Card */}
          <section className="login-card" aria-labelledby="login-card-title">
            <div className="login-card-header">
              <HeadingUsersIcon />
              <div>
                <h2 id="login-card-title" className="login-card-heading">
                  Login to KisanAI
                </h2>
                <p className="login-card-subheading">
                  Access your farmer account and get AI-powered crop support
                </p>
              </div>
            </div>

            <form className="login-form" onSubmit={handleSubmit} noValidate>
              {/* Email / Username */}
              <div className="login-field-group">
                <label htmlFor="login-identifier" className="login-sr-only">
                  Email / Username
                </label>
                <div className="login-input-wrap">
                  <span className="login-input-icon-left" aria-hidden="true">
                    <Mail size={20} strokeWidth={1.8} />
                  </span>
                  <input
                    id="login-identifier"
                    name="identifier"
                    type="text"
                    autoComplete="username"
                    value={identifier}
                    onChange={(e) => {
                      setIdentifier(e.target.value);
                      if (errors.identifier) {
                        setErrors((prev) => ({ ...prev, identifier: undefined }));
                      }
                    }}
                    placeholder="Email / Username"
                    className={`login-input${errors.identifier ? ' has-error' : ''}`}
                    aria-invalid={Boolean(errors.identifier)}
                    aria-describedby={errors.identifier ? 'login-identifier-error' : undefined}
                  />
                </div>
                {errors.identifier && (
                  <p id="login-identifier-error" className="login-field-error" role="alert">
                    {errors.identifier}
                  </p>
                )}
              </div>

              {/* Password */}
              <div className="login-field-group">
                <label htmlFor="login-password" className="login-sr-only">
                  Password
                </label>
                <div className="login-input-wrap">
                  <span className="login-input-icon-left" aria-hidden="true">
                    <Lock size={20} strokeWidth={1.8} />
                  </span>
                  <input
                    id="login-password"
                    name="password"
                    type={showPassword ? 'text' : 'password'}
                    autoComplete="current-password"
                    value={password}
                    onChange={(e) => {
                      setPassword(e.target.value);
                      if (errors.password) {
                        setErrors((prev) => ({ ...prev, password: undefined }));
                      }
                    }}
                    placeholder="Password"
                    className={`login-input${errors.password ? ' has-error' : ''}`}
                    aria-invalid={Boolean(errors.password)}
                    aria-describedby={errors.password ? 'login-password-error' : undefined}
                  />
                  <button
                    type="button"
                    className="login-password-toggle"
                    onClick={() => setShowPassword((prev) => !prev)}
                    aria-label={showPassword ? 'Hide password' : 'Show password'}
                    aria-pressed={showPassword}
                  >
                    {showPassword ? (
                      <EyeOff size={20} strokeWidth={1.8} />
                    ) : (
                      <Eye size={20} strokeWidth={1.8} />
                    )}
                  </button>
                </div>
                {errors.password && (
                  <p id="login-password-error" className="login-field-error" role="alert">
                    {errors.password}
                  </p>
                )}
              </div>

              {/* Remember me & Forgot Password? */}
              <div className="login-options-row">
                <label htmlFor="login-remember" className="login-remember-label">
                  <input
                    id="login-remember"
                    type="checkbox"
                    className="login-checkbox"
                    checked={rememberMe}
                    onChange={(e) => setRememberMe(e.target.checked)}
                  />
                  <span>Remember me</span>
                </label>

                <button
                  type="button"
                  className="login-forgot-link"
                  onClick={handleForgotPassword}
                >
                  Forgot Password?
                </button>
              </div>

              {/* Honest Backend Status Notice (no fake auth) */}
              {notice && (
                <div className="login-status-banner" role="status" aria-live="polite">
                  <Info size={17} strokeWidth={2} aria-hidden="true" />
                  <span>{notice.text}</span>
                </div>
              )}

              {/* Primary Login Button */}
              <button
                type="submit"
                className="login-submit-btn"
                disabled={isSubmitting}
              >
                <LogIn size={21} strokeWidth={2.2} aria-hidden="true" />
                <span>{isSubmitting ? 'Checking...' : 'Login'}</span>
              </button>
            </form>

            {/* Separator */}
            <div className="login-separator">
              <span>Don&apos;t have an account?</span>
            </div>

            {/* Outlined Create New Account Button */}
            <div className="login-create-wrap">
              <button
                type="button"
                className="login-create-btn"
                onClick={handleCreateAccount}
              >
                <UserPlus size={19} strokeWidth={2} aria-hidden="true" />
                <span>Create New Account</span>
              </button>
            </div>
          </section>

          {isDemoModeAllowed && (
            <section
              aria-label="Demo Account"
              style={{
                width: '100%',
                marginTop: '0.9rem',
                padding: '0.85rem 1.15rem',
                borderRadius: '14px',
                border: '1.3px solid #cbe5c8',
                background: '#f3fbf1',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                gap: '0.85rem',
                flexWrap: 'wrap',
              }}
            >
              <div style={{ minWidth: 0 }}>
                <div style={{ fontSize: '0.92rem', fontWeight: 700, color: '#144517' }}>
                  Demo Account
                </div>
                <div style={{ fontSize: '0.8rem', color: '#3b573e' }}>
                  Explore KisanAI using our demo account.
                </div>
              </div>
              <button
                type="button"
                onClick={() => {
                  if (loginAsDemo()) {
                    navigate('/dashboard');
                  }
                }}
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '0.45rem',
                  padding: '0.55rem 1.05rem',
                  borderRadius: '10px',
                  border: '1.5px solid #136e08',
                  background: '#136e08',
                  color: '#ffffff',
                  fontSize: '0.88rem',
                  fontWeight: 600,
                  cursor: 'pointer',
                  whiteSpace: 'nowrap',
                }}
              >
                <UserCheck size={16} aria-hidden="true" />
                Login as Demo
              </button>
            </section>
          )}
        </div>
      </section>
    </main>
  );
}
