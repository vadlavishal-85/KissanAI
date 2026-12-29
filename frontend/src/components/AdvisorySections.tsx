import { AlertTriangle, BookOpen, ShieldCheck } from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import type { AdvisoryOverallStatus, LLMGeneratedAdvisory, RetrievalData } from '../types/api';

interface AdvisorySectionsProps {
  overallStatus?: AdvisoryOverallStatus | null;
  advisory?: LLMGeneratedAdvisory | null;
  retrieval: RetrievalData;
  safetyNotice?: string;
}

export function AdvisorySections({
  overallStatus,
  advisory,
  retrieval,
  safetyNotice,
}: AdvisorySectionsProps) {
  const { language, t } = useLanguage();

  const badges: Array<{ label: string; cls: string }> = [];
  if (retrieval.query_intent_status === 'out_of_domain') {
    badges.push({ label: t.statusOutOfDomain, cls: 'badge-warn' });
  } else if (retrieval.query_intent_status === 'ambiguous') {
    badges.push({ label: t.statusAmbiguous, cls: 'badge-warn' });
  } else if (retrieval.evidence_status === 'empty_index') {
    badges.push({ label: t.statusEmptyIndex, cls: 'badge-warn' });
  } else if (retrieval.evidence_status === 'insufficient') {
    badges.push({ label: t.statusInsufficient, cls: 'badge-warn' });
  }

  if (overallStatus === 'blocked_unsafe_output') {
    badges.push({ label: t.statusBlockedUnsafe, cls: 'badge-danger' });
  } else if (overallStatus === 'provider_unavailable') {
    badges.push({ label: t.statusProviderUnavailable, cls: 'badge-warn' });
  } else if (overallStatus === 'llm_disabled') {
    badges.push({ label: t.statusLlmDisabled, cls: 'badge-info' });
  }

  return (
    <section className="card" aria-labelledby="advisory-heading">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
        <h2 id="advisory-heading" className="card-title" style={{ margin: 0, display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <BookOpen size={19} aria-hidden="true" />
          {t.advisoryHeading}
        </h2>
        {badges.length > 0 && (
          <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
            {badges.map((b) => (
              <span key={b.label} className={`status-badge ${b.cls}`}>
                {b.label}
              </span>
            ))}
          </div>
        )}
      </div>

      {language !== 'en' && !advisory && (
        <div className="notice notice-info" style={{ marginTop: '0.85rem' }}>
          <span>{t.advisoryEnglishFallbackNote}</span>
        </div>
      )}

      {advisory ? (
        <>
          <p style={{ margin: '0.65rem 0 0', fontSize: '0.82rem', color: 'var(--text-muted)' }}>
            {t.advisoryReturnedLangPrefix} <strong>{advisory.language.toUpperCase()}</strong>
          </p>

          <div className="advisory-block">
            <h4>{t.advisoryMeaningLabel}</h4>
            <p>{advisory.advisory_summary}</p>
            {advisory.prediction_explanation && (
              <p style={{ marginTop: '0.45rem', color: 'var(--text-secondary)' }}>
                {advisory.prediction_explanation}
              </p>
            )}
          </div>

          {advisory.observed_symptoms.length > 0 && (
            <div className="advisory-block">
              <h4>Observed Symptoms</h4>
              <ul className="clean-list">
                {advisory.observed_symptoms.map((item, i) => (
                  <li key={i}>{item}</li>
                ))}
              </ul>
            </div>
          )}

          {advisory.evidence_based_recommendations.length > 0 && (
            <div className="advisory-block">
              <h4>{t.advisoryActionsLabel}</h4>
              <ul className="clean-list">
                {advisory.evidence_based_recommendations.map((item, i) => (
                  <li key={i}>{item}</li>
                ))}
              </ul>
            </div>
          )}

          {advisory.precautions.length > 0 && (
            <div className="advisory-block">
              <h4>{t.advisoryPrecautionsLabel}</h4>
              <ul className="clean-list">
                {advisory.precautions.map((item, i) => (
                  <li key={i}>{item}</li>
                ))}
              </ul>
            </div>
          )}

          <div className="advisory-block">
            <h4>{t.advisoryExpertLabel}</h4>
            <p>{advisory.uncertainty_notice}</p>
          </div>

          {advisory.unsupported_topics.length > 0 && (
            <div className="advisory-block">
              <h4>{t.advisoryUnsupportedTopicsLabel}</h4>
              <ul className="clean-list">
                {advisory.unsupported_topics.map((item, i) => (
                  <li key={i}>{item}</li>
                ))}
              </ul>
            </div>
          )}
        </>
      ) : (
        <div
          className={`notice ${
            overallStatus === 'blocked_unsafe_output' ? 'notice-danger' : 'notice-info'
          }`}
          role="status"
          style={{ marginTop: '0.9rem' }}
        >
          {overallStatus === 'blocked_unsafe_output' ? (
            <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: 2 }} aria-hidden="true" />
          ) : (
            <ShieldCheck size={18} style={{ flexShrink: 0, marginTop: 2 }} aria-hidden="true" />
          )}
          <span>
            {safetyNotice ||
              (overallStatus === 'llm_disabled' ? t.advisoryDisabledNotice : retrieval.message)}
          </span>
        </div>
      )}
    </section>
  );
}
