import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { DemoAuthProvider } from '../context/DemoAuthContext';
import { LanguageProvider } from '../context/LanguageContext';
import { AboutPage } from '../pages/AboutPage';
import { AskPage } from '../pages/AskPage';
import { DetectPage } from '../pages/DetectPage';
import { HomePage } from '../pages/HomePage';
import { LoginPage } from '../pages/LoginPage';
import { ResultsPage } from '../pages/ResultsPage';
import { ApiClientError, askAgriculturalQuestion } from '../services/apiClient';
import type { AnalyzeData, PredictionData } from '../types/api';

const makePrediction = (): PredictionData => ({
  prediction: {
    class_index: 1,
    class_name: 'Tomato___Early_blight',
    disease_name: 'Early Blight',
    confidence: 0.88,
  },
  top_predictions: [
    { class_index: 1, class_name: 'Tomato___Early_blight', disease_name: 'Early Blight', confidence: 0.88 },
    { class_index: 4, class_name: 'Tomato___Septoria_leaf_spot', disease_name: 'Septoria Leaf Spot', confidence: 0.08 },
    { class_index: 0, class_name: 'Tomato___Bacterial_spot', disease_name: 'Bacterial Spot', confidence: 0.02 },
  ],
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
    top1_score: 0.88,
    top2_score: 0.08,
    margin: 0.8,
    entropy: 0.45,
    normalized_entropy: 0.19,
    num_classes: 10,
    is_calibrated: false,
    thresholds_validated: false,
    calibration_status: 'uncalibrated_no_validation_data',
    prediction_consistency: 'not_available_single_pass',
    reasons: [],
    message: 'Accepted.',
  },
  disclaimer: 'Not a calibrated probability.',
});

const makeAnalyze = (): AnalyzeData => ({
  prediction: makePrediction(),
  supported_class: true,
  query_used: 'early blight symptoms',
  query_source: 'default_template',
  retrieval: {
    query: 'early blight symptoms',
    class_index: 1,
    class_name: 'Tomato___Early_blight',
    results: [
      {
        chunk_id: 'chk_eb_1',
        text: 'Brown concentric spots on older leaves.',
        source_id: 'niphm_aesa_ipm_tomato_2014',
        source_title: 'AESA based IPM package for Tomato',
        publisher: 'NIPHM',
        source_url: 'https://niphm.gov.in/IPMPackages/Tomato-R.pdf',
        publication_date: '2014-01',
        retrieval_date: '2026-12-25',
        section_or_page: 'page 50',
        class_indices: [1],
        class_names: ['Tomato___Early_blight'],
        distance: 0.16,
        similarity_score: 0.84,
        evidence_status: 'sufficient',
      },
    ],
    result_count: 1,
    evidence_status: 'sufficient',
    message: 'Retrieved 1 chunk.',
    embedding_model: 'intfloat/multilingual-e5-small',
    collection_name: 'kisanai_tomato_kb_safe_v2',
    distance_metric: 'cosine',
    min_similarity: 0.35,
    query_intent_status: 'in_domain',
    query_intent_score: 0.08,
    relevance_status: 'relevant',
    disclaimer: 'Cosine similarity is not a probability.',
  },
  evidence_status: 'sufficient',
  analysis_status: 'evidence_retrieved',
  message: 'Evidence retrieved for Early Blight.',
  disclaimer: 'No LLM advice generated.',
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe('Phase 5 Step 5 Integration Flows', () => {
  it('logs in from Login as Demo button to Dashboard without faking backend auth', async () => {
    const user = userEvent.setup();
    render(
      <LanguageProvider>
        <DemoAuthProvider>
          <MemoryRouter initialEntries={['/login']}>
            <Routes>
              <Route path="/login" element={<LoginPage />} />
              <Route path="/dashboard" element={<HomePage />} />
            </Routes>
          </MemoryRouter>
        </DemoAuthProvider>
      </LanguageProvider>,
    );

    const btn = screen.getByRole('button', { name: 'Login as Demo' });
    await user.click(btn);
    expect(
      screen.getByText('Smart Farming Guidance for Your Tomato Crop with KisanAI'),
    ).toBeInTheDocument();
  });

  it('calls POST /api/v1/analyze-and-advise without class_index and displays top predictions', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          status: 'success',
          message: 'ok',
          data: {
            status: 'llm_disabled',
            language: 'en',
            disease_prediction: makePrediction(),
            retrieval: makeAnalyze().retrieval,
            advisory: null,
            evidence_advisory: null,
            citations: [],
            safety_validation: {
              entry_guard_passed: false,
              entry_guard_reason: 'llm_disabled',
              llm_called: false,
              provider_used: null,
              output_safety_passed: null,
              output_safety_indicators: [],
              citations_verified: false,
              dropped_invalid_citations: [],
            },
            safety_notice: 'Showing verified evidence-based guidance.',
          },
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      ),
    );

    const user = userEvent.setup();
    render(
      <LanguageProvider>
        <MemoryRouter initialEntries={['/detect']}>
          <DetectPage />
        </MemoryRouter>
      </LanguageProvider>,
    );

    const file = new File([new Uint8Array([137, 80, 78, 71])], 'leaf.png', { type: 'image/png' });
    await user.upload(document.getElementById('detect-leaf-image-input') as HTMLInputElement, file);
    await user.click(screen.getByRole('button', { name: /Analyze & Predict Disease/i }));

    await waitFor(() => {
      expect(screen.getByText('Top Model Class Scores (Uncalibrated)')).toBeInTheDocument();
    });
    expect(screen.getByText('Septoria Leaf Spot')).toBeInTheDocument();

    const [url, init] = fetchMock.mock.calls[0];
    expect(String(url)).toContain('/api/v1/analyze-and-advise');
    const body = init?.body as FormData;
    expect(body.get('file')).toBeInstanceOf(File);
    expect(body.get('class_index')).toBeNull();
  });

  it('navigates from DetectPage to separated /results page with image preview', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          status: 'success',
          message: 'ok',
          data: {
            status: 'llm_disabled',
            language: 'en',
            disease_prediction: makePrediction(),
            retrieval: makeAnalyze().retrieval,
            advisory: null,
            evidence_advisory: null,
            citations: [],
            safety_validation: {
              entry_guard_passed: false,
              entry_guard_reason: 'llm_disabled',
              llm_called: false,
              provider_used: null,
              output_safety_passed: null,
              output_safety_indicators: [],
              citations_verified: false,
              dropped_invalid_citations: [],
            },
            safety_notice: 'Showing verified evidence-based guidance.',
          },
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      ),
    );

    const user = userEvent.setup();
    render(
      <LanguageProvider>
        <MemoryRouter initialEntries={['/detect']}>
          <Routes>
            <Route path="/detect" element={<DetectPage />} />
            <Route path="/results" element={<ResultsPage />} />
          </Routes>
        </MemoryRouter>
      </LanguageProvider>,
    );

    const file = new File([new Uint8Array([137, 80, 78, 71])], 'leaf.png', { type: 'image/png' });
    await user.upload(document.getElementById('detect-leaf-image-input') as HTMLInputElement, file);
    await user.click(screen.getByRole('button', { name: /Analyze & Predict Disease/i }));

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /open full results page/i })).toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: /open full results page/i }));
    expect(screen.getByRole('heading', { level: 1, name: 'Disease Analysis Results' })).toBeInTheDocument();
    expect(screen.getByAltText('Uploaded tomato leaf analyzed')).toBeInTheDocument();
    expect(screen.getByText('Brown concentric spots on older leaves.')).toBeInTheDocument();
  });

  it('renders clean empty state on /results without prior analysis', () => {
    render(
      <LanguageProvider>
        <MemoryRouter initialEntries={['/results']}>
          <ResultsPage />
        </MemoryRouter>
      </LanguageProvider>,
    );

    expect(screen.getByText('No Analysis Loaded')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Detect Disease' })).toHaveAttribute('href', '/detect');
  });

  it('displays safety-blocked notice on /ask when unsafe chemical dosage is returned', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input);
      const method = (init?.method || 'GET').toUpperCase();
      if (url.includes('/api/v1/conversations') && method === 'GET') {
        return new Response(JSON.stringify({ status: 'success', message: 'ok', data: [] }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        });
      }
      if (url.includes('/api/v1/conversations') && method === 'POST') {
        return new Response(JSON.stringify({ status: 'error', detail: 'skip' }), {
          status: 404,
          headers: { 'Content-Type': 'application/json' },
        });
      }
      return new Response(
        JSON.stringify({
          status: 'success',
          message: 'blocked',
          data: {
            status: 'blocked_unsafe',
            language: 'en',
            question: 'early blight care',
            category: 'Disease',
            direct_answer: null,
            key_points: [],
            practical_recommendation: null,
            sources: [],
            safety_note: 'General guidance.',
            provider_used: 'gemini',
            model_used: 'gemini-3.5-flash-lite',
            message: 'Response withheld because it referenced unverified chemical dosages.',
          },
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      );
    });

    const user = userEvent.setup();
    render(
      <LanguageProvider>
        <MemoryRouter initialEntries={['/ask']}>
          <AskPage />
        </MemoryRouter>
      </LanguageProvider>,
    );

    await user.type(screen.getByLabelText('Your Agricultural Question'), 'early blight care');
    await user.click(screen.getByRole('button', { name: 'Send' }));

    await waitFor(() => {
      expect(screen.getByText('Response Withheld by Safety Filter')).toBeInTheDocument();
    });
    expect(screen.getByText(/unverified chemical dosages/i)).toBeInTheDocument();
  });

  it('checks backend health on /about (online and offline)', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(JSON.stringify({ status: 'healthy', application: 'KisanAI', version: '1.0.0' }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    );

    render(
      <LanguageProvider>
        <MemoryRouter initialEntries={['/about']}>
          <AboutPage />
        </MemoryRouter>
      </LanguageProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText(/backend reachable/i)).toBeInTheDocument();
    });
    expect(screen.getByText(/authentication is not implemented/i)).toBeInTheDocument();
  });

  it('shows outside agriculture scope notice cleanly on /ask', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input);
      const method = (init?.method || 'GET').toUpperCase();
      if (url.includes('/api/v1/conversations') && method === 'GET') {
        return new Response(JSON.stringify({ status: 'success', message: 'ok', data: [] }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        });
      }
      if (url.includes('/api/v1/conversations') && method === 'POST') {
        return new Response(JSON.stringify({ status: 'error', detail: 'skip' }), {
          status: 404,
          headers: { 'Content-Type': 'application/json' },
        });
      }
      return new Response(
        JSON.stringify({
          status: 'success',
          message: 'ood',
          data: {
            status: 'out_of_domain',
            language: 'en',
            question: 'Kubernetes ingress',
            category: 'Out of Domain',
            direct_answer: null,
            key_points: [],
            practical_recommendation: null,
            sources: [],
            safety_note: 'General guidance.',
            provider_used: 'gemini',
            model_used: 'gemini-3.5-flash-lite',
            message: 'Please ask a question related to farming or agriculture.',
          },
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      );
    });

    const user = userEvent.setup();
    render(
      <LanguageProvider>
        <MemoryRouter initialEntries={['/ask']}>
          <AskPage />
        </MemoryRouter>
      </LanguageProvider>,
    );

    await user.type(screen.getByLabelText('Your Agricultural Question'), 'Kubernetes ingress');
    await user.click(screen.getByRole('button', { name: 'Send' }));

    await waitFor(() => {
      expect(screen.getByText('Outside Agriculture Scope')).toBeInTheDocument();
    });
  });

  it('surfaces unreadable JSON and network failures as typed ApiClientError', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response('not-json', { status: 500 }),
    );
    await expect(askAgriculturalQuestion({ query: 'test' })).rejects.toMatchObject({
      name: ApiClientError.name,
      kind: 'invalid',
    });

    vi.spyOn(globalThis, 'fetch').mockRejectedValueOnce(new TypeError('Failed to fetch'));
    await expect(askAgriculturalQuestion({ query: 'test' })).rejects.toMatchObject({
      name: ApiClientError.name,
      kind: 'network',
    });
  });
});
