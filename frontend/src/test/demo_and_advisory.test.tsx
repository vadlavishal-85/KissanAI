import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it } from 'vitest';
import { App } from '../App';
import { FarmerAdvisoryView } from '../components/FarmerAdvisoryView';
import { DemoAuthProvider } from '../context/DemoAuthContext';
import { LanguageProvider } from '../context/LanguageContext';
import type { PredictionData, RetrievalData } from '../types/api';

const makeRetrieval = (overrides: Partial<RetrievalData> = {}): RetrievalData => ({
  query: 'early blight',
  class_index: 1,
  class_name: 'Tomato___Early_blight',
  results: [
    {
      chunk_id: 'chk_eb',
      text: 'Dark brown concentric rings on older tomato leaves.',
      source_id: 'niphm_aesa_ipm_tomato_2014',
      source_title: 'AESA based IPM package for Tomato',
      publisher: 'NIPHM',
      source_url: 'https://niphm.gov.in/IPMPackages/Tomato-R.pdf',
      publication_date: '2014-01',
      retrieval_date: '2026-12-25',
      section_or_page: 'page 50',
      class_indices: [1],
      class_names: ['Tomato___Early_blight'],
      distance: 0.14,
      similarity_score: 0.86,
      evidence_status: 'sufficient',
    },
  ],
  result_count: 1,
  evidence_status: 'sufficient',
  message: 'ok',
  embedding_model: 'intfloat/multilingual-e5-small',
  collection_name: 'kisanai_tomato_kb_safe_v2',
  distance_metric: 'cosine',
  min_similarity: 0.35,
  query_intent_status: 'in_domain',
  query_intent_score: 0.08,
  relevance_status: 'relevant',
  disclaimer: 'cosine only',
  ...overrides,
});

const makePred = (classIndex: number, name: string): PredictionData => ({
  prediction: {
    class_index: classIndex,
    class_name: `Tomato___${name}`,
    disease_name: name,
    confidence: 0.871,
  },
  top_predictions: [],
  model: {
    architecture: 'EfficientNet-B0',
    experiment: 'Experiment C',
    input_size: 224,
    num_classes: 10,
    device: 'cpu',
    best_epoch: 8,
  },
  uncertainty: {
    status: 'accepted',
    is_reliable_for_advisory: true,
    top1_score: 0.871,
    top2_score: 0.05,
    margin: 0.821,
    entropy: 0.4,
    normalized_entropy: 0.17,
    num_classes: 10,
    is_calibrated: false,
    thresholds_validated: false,
    calibration_status: 'uncalibrated_no_validation_data',
    prediction_consistency: 'not_available_single_pass',
    reasons: [],
    message: 'Accepted.',
  },
  disclaimer: 'not calibrated',
});

describe('Demo Account & Protected Navigation', () => {
  beforeEach(() => {
    window.localStorage.clear();
    window.history.pushState({}, 'Root', '/dashboard');
  });

  it('redirects unauthenticated visitors from /dashboard to /login', () => {
    render(<App />);
    expect(screen.getByRole('heading', { level: 2, name: 'Login to KisanAI' })).toBeInTheDocument();
    expect(screen.getByText('Demo Account')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Login as Demo' })).toBeInTheDocument();
  });

  it('logs in via Login as Demo, persists across refresh, and logs out to /login', async () => {
    const user = userEvent.setup();
    const { unmount } = render(<App />);

    await user.click(screen.getByRole('button', { name: 'Login as Demo' }));
    expect(screen.getByText('Welcome, Farmer Friends!')).toBeInTheDocument();
    expect(window.localStorage.getItem('kisanai_demo_session_v1')).toContain('demo@kisanai.local');

    // Simulate page refresh
    unmount();
    render(<App />);
    expect(screen.getByText('Welcome, Farmer Friends!')).toBeInTheDocument();

    // Open profile dropdown and Logout returns to /login and clears session
    await user.click(screen.getByRole('button', { name: /KisanAI Demo/i }));
    await user.click(screen.getByRole('button', { name: 'Logout' }));
    expect(screen.getByRole('heading', { level: 2, name: 'Login to KisanAI' })).toBeInTheDocument();
    expect(window.localStorage.getItem('kisanai_demo_session_v1')).toBeNull();
  });
});

describe('FarmerAdvisoryView 8-Section Experience', () => {
  it('renders Healthy class distinctly with exact required wording', () => {
    render(
      <LanguageProvider>
        <DemoAuthProvider>
          <MemoryRouter>
            <FarmerAdvisoryView
              prediction={makePred(9, 'Healthy')}
              retrieval={makeRetrieval({ class_index: 9, results: [], result_count: 0, evidence_status: 'insufficient' })}
              overallStatus="abstained_entry_guard"
            />
          </MemoryRouter>
        </DemoAuthProvider>
      </LanguageProvider>,
    );

    expect(
      screen.getByText('The model prediction indicates a healthy-looking tomato leaf.'),
    ).toBeInTheDocument();
    expect(screen.queryByText(/unsupported_class/i)).not.toBeInTheDocument();
    expect(screen.getByText('1. Disease Identification')).toBeInTheDocument();
    expect(screen.getByText('8. Important Safety Information')).toBeInTheDocument();
  });

  it('renders deterministic evidence fallback cleanly when LLM is disabled', () => {
    render(
      <LanguageProvider>
        <DemoAuthProvider>
          <MemoryRouter>
            <FarmerAdvisoryView
              prediction={makePred(1, 'Early Blight')}
              overallStatus="llm_disabled"
              retrieval={makeRetrieval()}
              evidenceAdvisory={{
                mode: 'evidence_fallback',
                disease_class_index: 1,
                disease_name: 'Early Blight',
                identification_summary: 'Drawn from approved sources.',
                symptoms_note: 'General symptoms, not observed in your photo.',
                symptoms: ['Concentric bull’s eye spots on older foliage.'],
                causes: ['Fungal pathogen documented in NIPHM package.'],
                spread_and_survival: ['Survives in infected plant debris.'],
                favourable_conditions: ['Warm, rainy and wet weather.'],
                precautions: [],
                safe_management: ['Consult local agricultural officer.'],
                missing_sections: [],
                source_notes: [],
                verified_citations: [],
                evidence_language: 'en',
              }}
            />
          </MemoryRouter>
        </DemoAuthProvider>
      </LanguageProvider>,
    );

    expect(screen.getByText('Verified Evidence Guide')).toBeInTheDocument();
    expect(screen.getByText('Concentric bull’s eye spots on older foliage.')).toBeInTheDocument();
    expect(screen.getByText('2. What are the Symptoms?')).toBeInTheDocument();
    expect(screen.getByText('3. Why Does This Disease Occur?')).toBeInTheDocument();
    expect(screen.getByText('4. How Does It Spread?')).toBeInTheDocument();
    expect(screen.getByText('5. What Precautions Should I Take?')).toBeInTheDocument();
    expect(screen.getByText('6. Recommended Safe Management')).toBeInTheDocument();
    expect(screen.getByText('7. Supporting Agricultural Evidence')).toBeInTheDocument();
    expect(screen.getByText('Source verified')).toBeInTheDocument();
  });

  it('handles unsupported disease class (Late Blight) honestly without fake treatment', () => {
    render(
      <LanguageProvider>
        <DemoAuthProvider>
          <MemoryRouter>
            <FarmerAdvisoryView
              prediction={makePred(2, 'Late Blight')}
              retrieval={makeRetrieval({ class_index: 2, results: [], result_count: 0, evidence_status: 'insufficient' })}
              overallStatus="abstained_entry_guard"
            />
          </MemoryRouter>
        </DemoAuthProvider>
      </LanguageProvider>,
    );

    expect(
      screen.getByText(/lacks sufficient approved evidence to provide a verified advisory/i),
    ).toBeInTheDocument();
  });
});
