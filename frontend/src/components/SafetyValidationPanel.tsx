import { AlertTriangle, CheckCircle2, ShieldAlert, ShieldCheck } from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import type { SafetyValidationSummary } from '../types/api';

interface SafetyValidationPanelProps {
  safety: SafetyValidationSummary;
  overallStatus?: string;
}

export function SafetyValidationPanel({ safety, overallStatus }: SafetyValidationPanelProps) {
  const { t } = useLanguage();

  const guardPassed = safety.entry_guard_passed;
  const outputOk = safety.output_safety_passed !== false;
  const citationsOk = safety.citations_verified;

  const badgeClass = !guardPassed
    ? 'badge-warn'
    : !outputOk
      ? 'badge-danger'
      : 'badge-ok';

  const BadgeIcon = !guardPassed ? AlertTriangle : !outputOk ? ShieldAlert : ShieldCheck;

  return (
    <section className="card" aria-labelledby="safety-validation-heading">
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          gap: '0.75rem',
          flexWrap: 'wrap',
        }}
      >
        <h2
          id="safety-validation-heading"
          className="card-title"
          style={{ margin: 0, display: 'flex', alignItems: 'center', gap: '0.5rem' }}
        >
          <ShieldCheck size={19} aria-hidden="true" />
          {t.safetyValidationHeading}
        </h2>
        <span className={`status-badge ${badgeClass}`}>
          <BadgeIcon size={14} aria-hidden="true" />
          {overallStatus || (guardPassed ? 'validated' : 'guarded')}
        </span>
      </div>

      <div className="metrics-grid" style={{ marginTop: '0.9rem' }}>
        <div className="metric-box">
          <div className="metric-label">{t.svEntryGuardLabel}</div>
          <div className="metric-value" style={{ fontSize: '0.92rem' }}>
            {guardPassed ? t.svYes : t.svNo}
          </div>
        </div>
        <div className="metric-box">
          <div className="metric-label">{t.svLlmCalledLabel}</div>
          <div className="metric-value" style={{ fontSize: '0.92rem' }}>
            {safety.llm_called ? t.svYes : t.svNo}
          </div>
        </div>
        <div className="metric-box">
          <div className="metric-label">{t.svProviderLabel}</div>
          <div className="metric-value" style={{ fontSize: '0.92rem' }}>
            {safety.provider_used || 'none'}
          </div>
        </div>
        <div className="metric-box">
          <div className="metric-label">{t.svCitationsVerifiedLabel}</div>
          <div className="metric-value" style={{ fontSize: '0.92rem', display: 'inline-flex', alignItems: 'center', gap: '0.3rem' }}>
            {citationsOk && <CheckCircle2 size={15} aria-hidden="true" />}
            {citationsOk ? t.svYes : t.svNo}
          </div>
        </div>
      </div>

      <p style={{ margin: '0.45rem 0 0', fontSize: '0.88rem', color: 'var(--text-secondary)' }}>
        <strong>{t.svReasonLabel}:</strong> {safety.entry_guard_reason}
      </p>

      {safety.output_safety_indicators.length > 0 && (
        <div className="notice notice-danger" role="status" style={{ marginTop: '0.75rem' }}>
          <ShieldAlert size={18} style={{ flexShrink: 0, marginTop: 2 }} aria-hidden="true" />
          <div>
            <strong>{t.svIndicatorsLabel}</strong>
            <ul className="clean-list" style={{ marginTop: '0.25rem' }}>
              {safety.output_safety_indicators.map((ind, i) => (
                <li key={i}>{ind}</li>
              ))}
            </ul>
          </div>
        </div>
      )}

      {safety.dropped_invalid_citations.length > 0 && (
        <p style={{ margin: '0.5rem 0 0', fontSize: '0.82rem', color: 'var(--warn-text)' }}>
          {t.svDroppedCitationsLabel}: {safety.dropped_invalid_citations.join(', ')}
        </p>
      )}
    </section>
  );
}
