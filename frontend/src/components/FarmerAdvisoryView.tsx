import { useMemo } from 'react';
import {
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  ExternalLink,
  FileText,
  HelpCircle,
  Leaf,
  ShieldCheck,
  Sprout,
  Wind,
} from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import { useSarvamTranslation } from '../hooks/useSarvamTranslation';
import type {
  AdvisoryCitation,
  AdvisoryOverallStatus,
  DeterministicEvidenceAdvisory,
  LLMGeneratedAdvisory,
  PredictionData,
  RetrievalData,
  SafetyValidationSummary,
} from '../types/api';
import { SafetyNotice } from './SafetyNotice';

interface FarmerAdvisoryViewProps {
  prediction?: PredictionData | null;
  overallStatus?: AdvisoryOverallStatus | null;
  advisory?: LLMGeneratedAdvisory | null;
  evidenceAdvisory?: DeterministicEvidenceAdvisory | null;
  retrieval: RetrievalData;
  citations?: AdvisoryCitation[];
  safetyValidation?: SafetyValidationSummary | null;
  safetyNotice?: string;
}

export function FarmerAdvisoryView({
  prediction,
  overallStatus,
  advisory,
  evidenceAdvisory,
  retrieval,
  citations = [],
  safetyValidation,
  safetyNotice,
}: FarmerAdvisoryViewProps) {
  const { language, t } = useLanguage();
  const classIndex = prediction?.prediction.class_index ?? retrieval.class_index;
  const isHealthy = classIndex === 9;
  const isUnsupportedDisease =
    classIndex !== null && classIndex !== undefined && [2, 3, 6].includes(classIndex);
  const isUncertain =
    prediction?.uncertainty != null && prediction.uncertainty.status !== 'accepted';
  const isOod = retrieval.query_intent_status === 'out_of_domain';

  const rawSymptoms = advisory?.observed_symptoms.length
    ? advisory.observed_symptoms
    : evidenceAdvisory?.symptoms || [];
  const rawCauses = evidenceAdvisory?.causes || [];
  const rawSpread = evidenceAdvisory?.spread_and_survival || [];
  const rawConditions = evidenceAdvisory?.favourable_conditions || [];
  const rawPrecautions = advisory?.precautions.length
    ? advisory.precautions
    : evidenceAdvisory?.precautions || [];
  const rawManagement = advisory?.evidence_based_recommendations.length
    ? advisory.evidence_based_recommendations
    : evidenceAdvisory?.safe_management || [];

  // Translate English farmer-facing advisory content via Sarvam AI when language !== 'en'.
  // NEVER translates class IDs (Tomato___...), chunk IDs, URLs, or numeric confidence values.
  const backendAlreadyTranslated =
    (advisory && advisory.language === language && language !== 'en') ||
    (!advisory && evidenceAdvisory?.evidence_language === language && language !== 'en');

  const trEntries = useMemo(() => {
    const out: Record<string, string> = {};
    if (language === 'en' || backendAlreadyTranslated) return out;
    if (prediction?.prediction.disease_name) out.disease_name = prediction.prediction.disease_name;
    prediction?.top_predictions.forEach((p, i) => {
      out[`top_${i}`] = p.disease_name;
    });
    const summaryText = advisory?.advisory_summary || evidenceAdvisory?.identification_summary;
    if (summaryText) out.summary = summaryText;
    if (evidenceAdvisory?.symptoms_note) out.symptoms_note = evidenceAdvisory.symptoms_note;
    if (safetyNotice) out.safety_notice = safetyNotice;
    evidenceAdvisory?.source_notes.forEach((n, i) => { out[`src_note_${i}`] = n; });
    rawSymptoms.forEach((s, i) => { out[`sym_${i}`] = s; });
    rawCauses.forEach((c, i) => { out[`cau_${i}`] = c; });
    rawSpread.forEach((s, i) => { out[`spr_${i}`] = s; });
    rawConditions.forEach((c, i) => { out[`con_${i}`] = c; });
    rawPrecautions.forEach((p, i) => { out[`pre_${i}`] = p; });
    rawManagement.forEach((m, i) => { out[`mgt_${i}`] = m; });
    return out;
  }, [
    language,
    backendAlreadyTranslated,
    prediction,
    advisory,
    evidenceAdvisory,
    safetyNotice,
    rawSymptoms,
    rawCauses,
    rawSpread,
    rawConditions,
    rawPrecautions,
    rawManagement,
  ]);

  const sarvamTr = useSarvamTranslation(trEntries, language, 'en');
  const displayDiseaseName = prediction
    ? sarvamTr.getText('disease_name', prediction.prediction.disease_name)
    : '';
  const displaySummary =
    advisory?.advisory_summary || evidenceAdvisory?.identification_summary
      ? sarvamTr.getText('summary', advisory?.advisory_summary || evidenceAdvisory?.identification_summary || '')
      : null;
  const displaySymptomsNote = evidenceAdvisory?.symptoms_note
    ? sarvamTr.getText('symptoms_note', evidenceAdvisory.symptoms_note)
    : null;
  const displaySafetyNotice = safetyNotice ? sarvamTr.getText('safety_notice', safetyNotice) : undefined;
  const symptoms = rawSymptoms.map((s, i) => sarvamTr.getText(`sym_${i}`, s));
  const causes = rawCauses.map((c, i) => sarvamTr.getText(`cau_${i}`, c));
  const spread = rawSpread.map((s, i) => sarvamTr.getText(`spr_${i}`, s));
  const conditions = rawConditions.map((c, i) => sarvamTr.getText(`con_${i}`, c));
  const precautions = rawPrecautions.map((p, i) => sarvamTr.getText(`pre_${i}`, p));
  const management = rawManagement.map((m, i) => sarvamTr.getText(`mgt_${i}`, m));

  const activeBadge = (() => {
    if (isOod) return { label: t.statusOutOfDomain, cls: 'badge-warn' };
    if (advisory) return { label: t.aiSummaryBadge, cls: 'badge-ok' };
    if (evidenceAdvisory && evidenceAdvisory.mode === 'evidence_fallback') {
      return { label: t.evidenceFallbackBadge, cls: 'badge-ok' };
    }
    if (isHealthy) return { label: t.statusAccepted, cls: 'badge-ok' };
    if (isUnsupportedDisease) return { label: t.statusInsufficient, cls: 'badge-warn' };
    if (overallStatus === 'blocked_unsafe_output') {
      return { label: t.statusBlockedUnsafe, cls: 'badge-danger' };
    }
    if (retrieval.query_intent_status === 'ambiguous') {
      return { label: t.statusAmbiguous, cls: 'badge-warn' };
    }
    return null;
  })();

  const hasEvidence = retrieval.results.length > 0 || citations.length > 0;

  return (
    <div className="results-stack">
      {/* 1. Disease Identification */}
      <section className="card" aria-labelledby="sec-id-heading">
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            gap: '0.6rem',
            flexWrap: 'wrap',
          }}
        >
          <h2 id="sec-id-heading" className="card-title" style={{ margin: 0, display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
            <Leaf size={19} aria-hidden="true" />
            {t.secIdentification}
          </h2>
          <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
            {activeBadge && <span className={`status-badge ${activeBadge.cls}`}>{activeBadge.label}</span>}
            {overallStatus === 'llm_disabled' && isOod && (
              <span className="status-badge badge-info">{t.statusLlmDisabled}</span>
            )}
          </div>
        </div>

        {prediction && (
          <div className="metrics-grid" style={{ marginTop: '0.9rem' }}>
            <div className="metric-box">
              <div className="metric-label">{t.predictedDiseaseLabel}</div>
              <div className="metric-value">
                {isUncertain ? `${displayDiseaseName} (?)` : displayDiseaseName}
              </div>
            </div>
            <div className="metric-box">
              <div className="metric-label">{t.modelScoreLabel}</div>
              <div className="metric-value">
                {(prediction.prediction.confidence * 100).toFixed(1)}%
              </div>
            </div>
            <div className="metric-box">
              <div className="metric-label">{t.predictionStatusLabel}</div>
              <div className="metric-value" style={{ fontSize: '0.95rem' }}>
                {isUncertain
                  ? prediction.uncertainty?.status === 'abstained'
                    ? t.statusAbstained
                    : t.statusUncertain
                  : t.statusAccepted}
              </div>
            </div>
          </div>
        )}

        {isHealthy ? (
          <div className="notice notice-info" style={{ marginTop: '0.75rem' }}>
            <CheckCircle2 size={18} style={{ flexShrink: 0, marginTop: 2 }} aria-hidden="true" />
            <div>
              <strong>{t.healthyHeadline}</strong>
              <p style={{ margin: '0.3rem 0 0', fontSize: '0.9rem' }}>{t.healthyNote}</p>
            </div>
          </div>
        ) : isUnsupportedDisease ? (
          <div className="notice notice-warn" style={{ marginTop: '0.75rem' }}>
            <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: 2 }} aria-hidden="true" />
            <span>{t.unsupportedDiseaseNote}</span>
          </div>
        ) : isUncertain ? (
          <div className="notice notice-warn" style={{ marginTop: '0.75rem' }}>
            <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: 2 }} aria-hidden="true" />
            <div>
              <strong>
                {prediction?.uncertainty?.message ||
                  'This prediction is uncertain. Please upload a clearer, well-lit close-up of a single tomato leaf.'}
              </strong>
              {prediction?.uncertainty && prediction.uncertainty.reasons.length > 0 && (
                <ul className="clean-list" style={{ marginTop: '0.35rem' }}>
                  {prediction.uncertainty.reasons.map((reason, idx) => (
                    <li key={idx}>{reason}</li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        ) : (
          <p style={{ margin: '0.7rem 0 0', fontSize: '0.93rem', color: 'var(--text-secondary)' }}>
            {displaySummary ||
              (isOod
                ? language === 'hi'
                  ? 'यह प्रश्न टमाटर की खेती से बाहर का लगता है। कृपया टमाटर के रोग, लक्षण या सुरक्षित देखभाल के बारे में पूछें।'
                  : language === 'te'
                    ? 'ఈ ప్రశ్న టమాటా వ్యవసాయ పరిధికి వెలుపల ఉన్నట్లుంది. దయచేసి టమాటా ఆకు వ్యాధులు, లక్షణాలు లేదా సురక్షిత సంరక్షణ గురించి అడగండి.'
                    : 'This question appears to be outside tomato agriculture. Please ask about tomato leaf diseases, symptoms, or safe crop care.'
                : displaySafetyNotice || retrieval.message)}
          </p>
        )}

        {language !== 'en' && sarvamTr.status === 'error' && sarvamTr.errorMessage && (
          <div className="notice notice-warn" role="status" style={{ marginTop: '0.65rem', fontSize: '0.8rem' }}>
            <AlertTriangle size={15} style={{ flexShrink: 0, marginTop: 2 }} aria-hidden="true" />
            <span>{sarvamTr.errorMessage}</span>
          </div>
        )}

        {prediction && prediction.top_predictions.length > 0 && (
          <div style={{ marginTop: '0.9rem' }}>
            <h3 style={{ margin: '0 0 0.4rem', fontSize: '0.84rem', color: 'var(--text-secondary)', fontWeight: 600 }}>
              {t.topPredictionsHeading}
            </h3>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.3rem' }}>
              {prediction.top_predictions.map((item, idx) => (
                <div
                  key={item.class_index}
                  style={{
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'center',
                    fontSize: '0.84rem',
                    padding: '0.35rem 0.65rem',
                    borderRadius: '8px',
                    background: 'var(--bg-soft)',
                    border: '1px solid var(--border-subtle)',
                  }}
                >
                  <span>
                    <strong>{sarvamTr.getText(`top_${idx}`, item.disease_name)}</strong>{' '}
                    <span style={{ color: 'var(--text-muted)', fontSize: '0.76rem' }}>
                      ({item.class_name})
                    </span>
                  </span>
                  <span style={{ fontWeight: 600, color: 'var(--green-dark)' }}>
                    {(item.confidence * 100).toFixed(1)}%
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}

        {prediction && (
          <p style={{ margin: '0.7rem 0 0', fontSize: '0.8rem', color: 'var(--text-muted)' }}>
            {t.uncalibratedNote}
          </p>
        )}
      </section>

      {/* Only show disease-detail cards when request is in-domain */}
      {!isOod && (
        <>
          {/* 2. What are the Symptoms? */}
          <section className="card" aria-labelledby="sec-symptoms-heading">
            <h2 id="sec-symptoms-heading" className="card-title" style={{ display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
              <BookOpen size={18} aria-hidden="true" />
              {t.secSymptoms}
            </h2>
            {displaySymptomsNote && (
              <p style={{ margin: '0.25rem 0 0.55rem', fontSize: '0.82rem', color: 'var(--text-muted)' }}>
                {displaySymptomsNote}
              </p>
            )}
            {symptoms.length > 0 ? (
              <ul className="clean-list">
                {symptoms.map((s, i) => (
                  <li key={i}>{s}</li>
                ))}
              </ul>
            ) : (
              <p style={{ margin: 0, fontSize: '0.9rem', color: 'var(--text-secondary)' }}>
                {isHealthy
                  ? t.healthyNote
                  : 'No verified symptom details are available in KisanAI’s approved sources for this result.'}
              </p>
            )}
            {language !== 'en' && symptoms.length > 0 && !advisory && (
              <p style={{ margin: '0.55rem 0 0', fontSize: '0.79rem', color: 'var(--text-muted)' }}>
                {t.originalEnglishExcerptLabel}
              </p>
            )}
          </section>

          {/* 3. Why Does This Disease Occur? */}
          <section className="card" aria-labelledby="sec-causes-heading">
            <h2 id="sec-causes-heading" className="card-title" style={{ display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
              <HelpCircle size={18} aria-hidden="true" />
              {t.secCauses}
            </h2>
            {causes.length > 0 ? (
              <ul className="clean-list">
                {causes.map((c, i) => (
                  <li key={i}>{c}</li>
                ))}
              </ul>
            ) : (
              <p style={{ margin: 0, fontSize: '0.9rem', color: 'var(--text-secondary)' }}>
                {isHealthy
                  ? 'No disease pathogen applies to a healthy-looking leaf indication.'
                  : 'Verified causal organism information is not yet available in KisanAI’s approved knowledge base for this condition.'}
              </p>
            )}
          </section>

          {/* 4. How Does It Spread? */}
          <section className="card" aria-labelledby="sec-spread-heading">
            <h2 id="sec-spread-heading" className="card-title" style={{ display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
              <Wind size={18} aria-hidden="true" />
              {t.secSpread}
            </h2>
            {spread.length > 0 ? (
              <ul className="clean-list">
                {spread.map((s, i) => (
                  <li key={i}>{s}</li>
                ))}
              </ul>
            ) : (
              <p style={{ margin: 0, fontSize: '0.9rem', color: 'var(--text-secondary)' }}>
                Survival and spread details are not included in the currently approved source excerpts for this result.
              </p>
            )}
            {conditions.length > 0 && (
              <div style={{ marginTop: '0.85rem' }}>
                <h3 style={{ margin: '0 0 0.35rem', fontSize: '0.9rem', color: 'var(--green-dark)' }}>
                  {t.secConditions}
                </h3>
                <ul className="clean-list">
                  {conditions.map((c, i) => (
                    <li key={i}>{c}</li>
                  ))}
                </ul>
              </div>
            )}
          </section>

          {/* 5. What Precautions Should I Take? */}
          <section className="card" aria-labelledby="sec-precautions-heading">
            <h2 id="sec-precautions-heading" className="card-title" style={{ display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
              <ShieldCheck size={18} aria-hidden="true" />
              {t.secPrecautions}
            </h2>
            {precautions.length > 0 ? (
              <ul className="clean-list">
                {precautions.map((p, i) => (
                  <li key={i}>{p}</li>
                ))}
              </ul>
            ) : (
              <p style={{ margin: 0, fontSize: '0.9rem', color: 'var(--text-secondary)' }}>
                Specific disease-level preventive steps are not yet included in the approved safe knowledge base for this condition. Avoid relying on unverified chemical advice and consult a local agricultural officer.
              </p>
            )}
          </section>

          {/* 6. Recommended Safe Management */}
          <section className="card card-tint" aria-labelledby="sec-management-heading">
            <h2 id="sec-management-heading" className="card-title" style={{ display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
              <Sprout size={18} aria-hidden="true" />
              {t.secManagement}
            </h2>
            {management.length > 0 ? (
              <ul className="clean-list">
                {management.map((m, i) => (
                  <li key={i}>{m}</li>
                ))}
              </ul>
            ) : (
              <p style={{ margin: 0, fontSize: '0.9rem', color: 'var(--text-secondary)' }}>
                Consult a local agricultural extension officer before taking crop-management action. KisanAI does not generate pesticide dosages or chemical spray schedules.
              </p>
            )}
          </section>

          {/* 7. Supporting Agricultural Evidence */}
          <section className="card" aria-labelledby="sec-evidence-heading">
            <h2 id="sec-evidence-heading" className="card-title" style={{ display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
              <FileText size={18} aria-hidden="true" />
              {t.secEvidence}
            </h2>
            {language !== 'en' && hasEvidence && (
              <div className="notice notice-info" style={{ marginBottom: '0.75rem' }}>
                <span>{t.advisoryEnglishFallbackNote}</span>
              </div>
            )}
            {evidenceAdvisory?.source_notes.map((note, idx) => (
              <div key={idx} className="notice notice-warn" style={{ marginBottom: '0.75rem', fontSize: '0.84rem' }}>
                <AlertTriangle size={16} style={{ flexShrink: 0, marginTop: 2 }} aria-hidden="true" />
                <span>{sarvamTr.getText(`src_note_${idx}`, note)}</span>
              </div>
            ))}
            {hasEvidence ? (
              <div>
                {retrieval.results.length > 0
                  ? retrieval.results.map((item) => (
                      <article key={item.chunk_id} className="evidence-item">
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
                          <div className="evidence-title">{item.source_title || item.source_id}</div>
                          <span className="status-badge badge-ok" style={{ fontSize: '0.72rem' }}>
                            <CheckCircle2 size={12} aria-hidden="true" />
                            {t.citationVerifiedLabel}
                          </span>
                        </div>
                        <div className="evidence-meta">
                          {t.evidenceSourceLabel}: {item.publisher || item.source_id} · {item.section_or_page} ·{' '}
                          <em>{t.originalEnglishExcerptLabel}</em>
                        </div>
                        <p className="evidence-text">{item.text}</p>
                        {item.source_url && (
                          <a
                            href={item.source_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            style={{ fontSize: '0.84rem', display: 'inline-flex', alignItems: 'center', gap: '0.3rem', fontWeight: 500 }}
                          >
                            {t.evidenceOpenSource}
                            <ExternalLink size={13} aria-hidden="true" />
                          </a>
                        )}
                      </article>
                    ))
                  : citations.map((c) => (
                      <article key={c.chunk_id} className="evidence-item">
                        <div className="evidence-title">{c.source_title || c.source_id}</div>
                        <div className="evidence-meta">
                          {c.source_id} ({c.section_or_page})
                        </div>
                        {c.source_url && (
                          <a href={c.source_url} target="_blank" rel="noopener noreferrer">
                            {t.evidenceOpenSource}
                          </a>
                        )}
                      </article>
                    ))}
              </div>
            ) : (
              <p style={{ margin: 0, fontSize: '0.9rem', color: 'var(--text-secondary)' }}>
                {isHealthy
                  ? 'Healthy-leaf reference evidence is not yet included in the approved knowledge base. Continue routine field monitoring.'
                  : 'No approved source excerpts matched this request. Please verify symptoms with a local agricultural officer.'}
              </p>
            )}
          </section>
        </>
      )}

      {/* 8. Important Safety Information (with collapsible reviewer technical details) */}
      <section aria-labelledby="sec-safety-heading">
        <h2 id="sec-safety-heading" style={{ fontSize: '1.05rem', color: 'var(--green-dark)', margin: '0 0 0.55rem' }}>
          {t.secSafety}
        </h2>
        <SafetyNotice />
        {safetyValidation && (
          <details
            style={{
              marginTop: '0.65rem',
              padding: '0.65rem 0.9rem',
              borderRadius: '10px',
              border: '1px solid var(--border-subtle)',
              background: 'var(--bg-soft)',
              fontSize: '0.82rem',
              color: 'var(--text-secondary)',
            }}
          >
            <summary style={{ cursor: 'pointer', fontWeight: 600, color: 'var(--green-dark)' }}>
              {t.technicalDetailsToggle}
            </summary>
            <div style={{ marginTop: '0.55rem', display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
              <div>Status: <code>{overallStatus || 'n/a'}</code></div>
              <div>Entry guard passed: <code>{String(safetyValidation.entry_guard_passed)}</code> ({safetyValidation.entry_guard_reason})</div>
              <div>LLM called: <code>{String(safetyValidation.llm_called)}</code> · Provider: <code>{safetyValidation.provider_used || 'none'}</code></div>
              <div>Citations verified: <code>{String(safetyValidation.citations_verified)}</code></div>
              {safetyValidation.output_safety_indicators.length > 0 && (
                <div>Safety filter indicators: <code>{safetyValidation.output_safety_indicators.join(', ')}</code></div>
              )}
              {safetyValidation.dropped_invalid_citations.length > 0 && (
                <div>Dropped citations: <code>{safetyValidation.dropped_invalid_citations.join(', ')}</code></div>
              )}
            </div>
          </details>
        )}
      </section>
    </div>
  );
}
