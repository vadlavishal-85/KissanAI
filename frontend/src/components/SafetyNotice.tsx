import { ShieldAlert } from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';

interface SafetyNoticeProps {
  compact?: boolean;
}

export function SafetyNotice({ compact = false }: SafetyNoticeProps) {
  const { t } = useLanguage();
  return (
    <section className={compact ? 'notice notice-warn' : 'card card-tint'} aria-labelledby="safety-heading">
      {compact ? (
        <>
          <ShieldAlert size={18} style={{ flexShrink: 0, marginTop: 2 }} aria-hidden="true" />
          <span>
            <strong>{t.importantNoticePrefix}</strong> {t.importantNoticeText}
          </span>
        </>
      ) : (
        <>
          <h2 id="safety-heading" className="card-title" style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <ShieldAlert size={19} aria-hidden="true" />
            {t.safetyHeading}
          </h2>
          <p style={{ margin: '0.45rem 0 0', fontSize: '0.9rem', color: 'var(--text-secondary)' }}>
            {t.safetyText}
          </p>
        </>
      )}
    </section>
  );
}
