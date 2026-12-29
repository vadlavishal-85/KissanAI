import { useEffect, useState } from 'react';
import { ArrowLeft, Image as ImageIcon, Leaf, MessageCircleQuestion, ShieldCheck } from 'lucide-react';
import { Link, useLocation } from 'react-router-dom';
import { EvidenceCitations } from '../components/EvidenceCitations';
import { FarmerAdvisoryView } from '../components/FarmerAdvisoryView';
import { PredictionCard } from '../components/PredictionCard';
import { SafetyNotice } from '../components/SafetyNotice';
import { useLanguage } from '../context/LanguageContext';
import {
  SUPPORTED_CLASS_INDICES,
  type AdvisoryResponseData,
  type AnalyzeData,
  type PredictionData,
} from '../types/api';

export type ResultsRouteState =
  | { mode: 'predict'; prediction: PredictionData; fileName?: string; file?: File }
  | { mode: 'analyze'; analysis: AnalyzeData; fileName?: string; file?: File }
  | { mode: 'advise'; result: AdvisoryResponseData; fileName?: string; file?: File };

export function ResultsPage() {
  const { t } = useLanguage();
  const location = useLocation();
  const state = (location.state as ResultsRouteState | null) || null;
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);

  useEffect(() => {
    const file = state?.file;
    if (!file) {
      setPreviewUrl(null);
      return;
    }
    const url = URL.createObjectURL(file);
    setPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [state?.file]);

  if (!state) {
    return (
      <div className="container">
        <div className="page-header">
          <h1 className="page-title">{t.resultsPageTitle}</h1>
          <p className="page-subtitle">{t.resultsPageSubtitle}</p>
        </div>
        <div className="card empty-state" style={{ maxWidth: 620 }}>
          <div className="empty-state-icon" aria-hidden="true">
            <Leaf size={24} />
          </div>
          <h2 className="card-title">{t.resultsEmptyTitle}</h2>
          <p style={{ margin: '0 0 1.25rem', fontSize: '0.92rem' }}>{t.resultsEmptyDesc}</p>
          <div style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap', justifyContent: 'center' }}>
            <Link to="/detect" className="btn btn-primary">
              <ArrowLeft size={16} aria-hidden="true" />
              {t.navDetect}
            </Link>
            <Link to="/ask" className="btn btn-secondary">
              <MessageCircleQuestion size={16} aria-hidden="true" />
              {t.navAsk}
            </Link>
          </div>
        </div>
      </div>
    );
  }

  const prediction =
    state.mode === 'predict'
      ? state.prediction
      : state.mode === 'analyze'
        ? state.analysis.prediction
        : state.result.disease_prediction;

  const supportedClass = prediction
    ? SUPPORTED_CLASS_INDICES.has(prediction.prediction.class_index)
    : null;

  return (
    <div className="container">
      <div className="page-header" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '1rem', flexWrap: 'wrap' }}>
        <div>
          <h1 className="page-title">{t.resultsPageTitle}</h1>
          <p className="page-subtitle">
            {t.resultsPageSubtitle}
            {state.fileName ? ` (${state.fileName})` : ''}
          </p>
        </div>
        <div style={{ display: 'flex', gap: '0.6rem', flexWrap: 'wrap' }}>
          <Link to="/detect" className="btn btn-secondary">
            <ArrowLeft size={16} aria-hidden="true" />
            {t.navDetect}
          </Link>
          <Link to="/ask" className="btn btn-primary">
            <MessageCircleQuestion size={16} aria-hidden="true" />
            {t.navAsk}
          </Link>
        </div>
      </div>

      <div className="results-stack" style={{ maxWidth: 960 }}>
        {/* 1. Uploaded Image */}
        {previewUrl && (
          <section className="card" aria-label="Uploaded tomato leaf image">
            <h2 className="card-title" style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <ImageIcon size={19} aria-hidden="true" />
              {state.fileName || 'Uploaded Tomato Leaf Image'}
            </h2>
            <img
              src={previewUrl}
              alt="Uploaded tomato leaf analyzed"
              style={{
                maxWidth: 320,
                maxHeight: 240,
                borderRadius: 12,
                objectFit: 'cover',
                marginTop: '0.6rem',
                border: '1px solid var(--border-subtle)',
              }}
            />
          </section>
        )}

        {/* 2. Disease Prediction (for predict & analyze modes; advise mode renders full 8-section view below) */}
        {state.mode !== 'advise' && prediction && (
          <PredictionCard prediction={prediction} supportedClass={supportedClass} />
        )}

        {/* Limitations (for predict & analyze modes) */}
        {state.mode !== 'advise' && (
          <section className="card card-tint" aria-labelledby="results-limitations-heading">
            <h2 id="results-limitations-heading" className="card-title">
              {t.limitationsHeading}
            </h2>
            <p style={{ margin: '0.35rem 0 0', fontSize: '0.9rem', color: 'var(--text-secondary)' }}>
              {t.limitationsText}
            </p>
          </section>
        )}

        {/* 2. Retrieval Evidence + 3. Generated Advisory (strictly separated) */}
        {state.mode === 'analyze' && (
          <>
            <section className="card card-tint">
              <h2 className="card-title" style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <ShieldCheck size={19} aria-hidden="true" />
                {t.resultsAnalysisStatusLabel}
              </h2>
              <p style={{ margin: '0.4rem 0 0', fontSize: '0.9rem', color: 'var(--text-secondary)' }}>
                {state.analysis.message}
              </p>
              <p style={{ margin: '0.35rem 0 0', fontSize: '0.82rem', color: 'var(--text-muted)' }}>
                {state.analysis.disclaimer}
              </p>
            </section>

            <EvidenceCitations evidence={state.analysis.retrieval.results} />
          </>
        )}

        {state.mode === 'advise' && (
          <FarmerAdvisoryView
            prediction={state.result.disease_prediction}
            overallStatus={state.result.status}
            advisory={state.result.advisory}
            evidenceAdvisory={state.result.evidence_advisory}
            retrieval={state.result.retrieval}
            citations={state.result.citations}
            safetyValidation={state.result.safety_validation}
            safetyNotice={state.result.safety_notice}
          />
        )}

        {state.mode !== 'advise' && <SafetyNotice />}
      </div>
    </div>
  );
}
