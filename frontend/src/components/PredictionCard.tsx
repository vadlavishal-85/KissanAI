import { useMemo } from 'react';
import { AlertTriangle, CheckCircle2, Info, ShieldAlert } from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import { useSarvamTranslation } from '../hooks/useSarvamTranslation';
import type { PredictionData } from '../types/api';

interface PredictionCardProps {
  prediction: PredictionData;
  supportedClass?: boolean | null;
}

export function PredictionCard({ prediction, supportedClass }: PredictionCardProps) {
  const { language, t } = useLanguage();
  const unc = prediction.uncertainty;
  const isReliable = unc ? unc.status === 'accepted' : true;

  // Translate ONLY farmer-facing disease names (NEVER class_name IDs or numeric confidence!).
  const trEntries = useMemo(() => {
    const out: Record<string, string> = { main: prediction.prediction.disease_name };
    prediction.top_predictions.forEach((item, i) => {
      out[`top_${i}`] = item.disease_name;
    });
    return out;
  }, [prediction]);
  const tr = useSarvamTranslation(trEntries, language, 'en');

  const badgeClass = !unc
    ? 'badge-info'
    : unc.status === 'accepted'
      ? 'badge-ok'
      : unc.status === 'uncertain'
        ? 'badge-warn'
        : 'badge-danger';

  const statusText = !unc
    ? '—'
    : unc.status === 'accepted'
      ? t.statusAccepted
      : unc.status === 'uncertain'
        ? t.statusUncertain
        : t.statusAbstained;

  const BadgeIcon = !unc
    ? Info
    : unc.status === 'accepted'
      ? CheckCircle2
      : unc.status === 'uncertain'
        ? AlertTriangle
        : ShieldAlert;

  return (
    <section className="card" aria-labelledby="analysis-result-heading">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
        <h2 id="analysis-result-heading" className="card-title" style={{ margin: 0 }}>
          {t.resultHeading}
        </h2>
        <span className={`status-badge ${badgeClass}`}>
          <BadgeIcon size={14} aria-hidden="true" />
          {statusText}
        </span>
      </div>

      {supportedClass === false && (
        <div className="notice notice-warn" role="status" style={{ marginTop: '0.9rem' }}>
          <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: 2 }} aria-hidden="true" />
          <span>{t.statusUnsupportedClass}</span>
        </div>
      )}

      <div className="metrics-grid">
        <div className="metric-box">
          <div className="metric-label">{t.predictedDiseaseLabel}</div>
          <div className="metric-value">
            {isReliable
              ? tr.getText('main', prediction.prediction.disease_name)
              : `${tr.getText('main', prediction.prediction.disease_name)} (?)`}
          </div>
        </div>
        <div className="metric-box">
          <div className="metric-label">{t.modelScoreLabel}</div>
          <div className="metric-value">{(prediction.prediction.confidence * 100).toFixed(1)}%</div>
        </div>
        <div className="metric-box">
          <div className="metric-label">{t.predictionStatusLabel}</div>
          <div className="metric-value" style={{ fontSize: '0.96rem' }}>
            {statusText}
          </div>
        </div>
        <div className="metric-box">
          <div className="metric-label">{t.predictionMarginLabel}</div>
          <div className="metric-value">
            {unc ? `${(unc.margin * 100).toFixed(1)}%` : '—'}
          </div>
        </div>
        {unc && (
          <>
            <div className="metric-box">
              <div className="metric-label">{t.uncertaintyStatusLabel}</div>
              <div className="metric-value" style={{ fontSize: '0.92rem' }}>
                {unc.is_calibrated ? 'Calibrated' : 'Uncalibrated'}
              </div>
            </div>
            <div className="metric-box">
              <div className="metric-label">{t.entropyLabel}</div>
              <div className="metric-value">{unc.normalized_entropy.toFixed(3)}</div>
            </div>
          </>
        )}
      </div>

      {unc && unc.reasons.length > 0 && (
        <div className="notice notice-warn" role="status" style={{ marginBottom: '0.75rem' }}>
          <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: 2 }} aria-hidden="true" />
          <div>
            <strong>{unc.message}</strong>
            <ul className="clean-list" style={{ marginTop: '0.35rem' }}>
              {unc.reasons.map((r, i) => (
                <li key={i}>{r}</li>
              ))}
            </ul>
          </div>
        </div>
      )}

      {prediction.top_predictions.length > 0 && (
        <div style={{ marginTop: '0.85rem', marginBottom: '0.75rem' }}>
          <h3 style={{ margin: '0 0 0.45rem', fontSize: '0.86rem', color: 'var(--text-secondary)', fontWeight: 600 }}>
            {t.topPredictionsHeading}
          </h3>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
            {prediction.top_predictions.map((item, i) => (
              <div
                key={item.class_index}
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  fontSize: '0.85rem',
                  padding: '0.35rem 0.65rem',
                  borderRadius: '8px',
                  background: 'var(--bg-soft)',
                  border: '1px solid var(--border-subtle)',
                }}
              >
                <span>
                  <strong>{tr.getText(`top_${i}`, item.disease_name)}</strong>{' '}
                  <span style={{ color: 'var(--text-muted)', fontSize: '0.78rem' }}>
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

      <p style={{ margin: 0, fontSize: '0.84rem', color: 'var(--text-muted)' }}>
        {t.uncalibratedNote}
      </p>
    </section>
  );
}
