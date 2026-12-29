import { useEffect, useMemo, useState } from 'react';
import { CheckCircle2, Info, ShieldCheck, XCircle } from 'lucide-react';
import { Link } from 'react-router-dom';
import { SafetyNotice } from '../components/SafetyNotice';
import { useLanguage } from '../context/LanguageContext';
import { useSarvamTranslation } from '../hooks/useSarvamTranslation';
import { SUPPORTED_DISEASES, UNSUPPORTED_DISEASES } from '../i18n/translations';
import { checkBackendHealth, getApiBaseUrl } from '../services/apiClient';

export function AboutPage() {
  const { language, t } = useLanguage();
  const [backendStatus, setBackendStatus] = useState<'checking' | 'online' | 'offline'>('checking');

  const diseaseEntries = useMemo(() => {
    const out: Record<string, string> = {};
    SUPPORTED_DISEASES.forEach((d, i) => {
      out[`sup_${i}`] = d;
    });
    UNSUPPORTED_DISEASES.forEach((d, i) => {
      out[`unsup_${i}`] = d;
    });
    return out;
  }, []);
  const diseaseTr = useSarvamTranslation(diseaseEntries, language, 'en');

  useEffect(() => {
    let active = true;
    void checkBackendHealth()
      .then(() => {
        if (active) setBackendStatus('online');
      })
      .catch(() => {
        if (active) setBackendStatus('offline');
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="container">
      <div className="page-header">
        <h1 className="page-title">{t.aboutTitle}</h1>
        <p className="page-subtitle">{t.aboutDesc}</p>
      </div>

      <section className="section" style={{ paddingTop: 0 }}>
        <h2 className="section-heading">{t.howTitle}</h2>
        <p className="section-sub">{t.howSubtitle}</p>
        <div className="steps-grid">
          <article className="card">
            <h3 className="card-title">{t.howStep1Title}</h3>
            <p style={{ margin: 0, color: 'var(--text-secondary)', fontSize: '0.92rem' }}>
              {t.howStep1Desc}
            </p>
          </article>
          <article className="card">
            <h3 className="card-title">{t.howStep2Title}</h3>
            <p style={{ margin: 0, color: 'var(--text-secondary)', fontSize: '0.92rem' }}>
              {t.howStep2Desc}
            </p>
          </article>
          <article className="card">
            <h3 className="card-title">{t.howStep3Title}</h3>
            <p style={{ margin: 0, color: 'var(--text-secondary)', fontSize: '0.92rem' }}>
              {t.howStep3Desc}
            </p>
          </article>
        </div>
      </section>

      <section className="about-grid" style={{ marginBottom: '1.5rem' }}>
        <div className="card">
          <h3 className="card-title">{t.aboutSupportedTitle}</h3>
          <div className="tag-list">
            {SUPPORTED_DISEASES.map((name, i) => (
              <span key={name} className="tag tag-ok">
                {diseaseTr.getText(`sup_${i}`, name)}
              </span>
            ))}
          </div>
        </div>
        <div className="card">
          <h3 className="card-title">{t.aboutUnsupportedTitle}</h3>
          <div className="tag-list">
            {UNSUPPORTED_DISEASES.map((name, i) => (
              <span key={name} className="tag tag-warn">
                {diseaseTr.getText(`unsup_${i}`, name)}
              </span>
            ))}
          </div>
        </div>
        <div className="card">
          <h3 className="card-title" style={{ display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
            <ShieldCheck size={18} aria-hidden="true" />
            {t.systemStatusTitle}
          </h3>
          <div style={{ marginTop: '0.55rem', display: 'flex', flexDirection: 'column', gap: '0.55rem', fontSize: '0.9rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
              {backendStatus === 'online' ? (
                <CheckCircle2 size={16} color="var(--green-primary)" aria-hidden="true" />
              ) : backendStatus === 'offline' ? (
                <XCircle size={16} color="var(--danger-text)" aria-hidden="true" />
              ) : (
                <Info size={16} color="var(--text-muted)" aria-hidden="true" />
              )}
              <span>
                {backendStatus === 'online'
                  ? t.backendOnline
                  : backendStatus === 'offline'
                    ? t.backendOffline
                    : t.backendChecking}{' '}
                (<code>{getApiBaseUrl()}</code>)
              </span>
            </div>
            <p style={{ margin: 0, fontSize: '0.84rem', color: 'var(--text-secondary)' }}>
              {t.authPendingNote}
            </p>
            <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', marginTop: '0.25rem' }}>
              <Link to="/detect" className="btn btn-primary" style={{ padding: '0.45rem 0.9rem', fontSize: '0.86rem' }}>
                {t.navDetect}
              </Link>
              <Link to="/ask" className="btn btn-secondary" style={{ padding: '0.45rem 0.9rem', fontSize: '0.86rem' }}>
                {t.navAsk}
              </Link>
              <Link to="/login" className="btn btn-secondary" style={{ padding: '0.45rem 0.9rem', fontSize: '0.86rem' }}>
                {t.navLogin}
              </Link>
            </div>
          </div>
        </div>
      </section>

      <SafetyNotice />
    </div>
  );
}
