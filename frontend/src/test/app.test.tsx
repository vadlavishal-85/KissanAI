import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { AppLayout } from '../components/AppLayout';
import { DemoAuthProvider } from '../context/DemoAuthContext';
import { LanguageProvider } from '../context/LanguageContext';
import { AskPage } from '../pages/AskPage';
import { DetectPage } from '../pages/DetectPage';
import { HomePage } from '../pages/HomePage';
import type { AdvisoryResponseData, RetrievalData } from '../types/api';

const makeRetrieval = (overrides: Partial<RetrievalData> = {}): RetrievalData => ({
  query: 'early blight symptoms',
  class_index: 1,
  class_name: 'Tomato___Early_blight',
  results: [
    {
      chunk_id: 'chk_eb_1',
      text: 'Dark brown concentric rings appear on older tomato leaves.',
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
  message: 'Retrieved 1 relevant agricultural evidence chunk(s).',
  embedding_model: 'intfloat/multilingual-e5-small',
  collection_name: 'kisanai_tomato_kb_safe_v2',
  distance_metric: 'cosine',
  min_similarity: 0.35,
  query_intent_status: 'in_domain',
  query_intent_score: 0.09,
  relevance_status: 'relevant',
  disclaimer: 'Similarity scores reflect vector closeness only.',
  ...overrides,
});

const makeAdvisoryPayload = (
  overrides: Partial<AdvisoryResponseData> = {},
): AdvisoryResponseData => ({
  status: 'advisory_generated',
  language: 'en',
  disease_prediction: {
    prediction: {
      class_index: 1,
      class_name: 'Tomato___Early_blight',
      disease_name: 'Early Blight',
      confidence: 0.91,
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
      top1_score: 0.91,
      top2_score: 0.05,
      margin: 0.86,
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
    disclaimer: 'Not a calibrated probability.',
  },
  retrieval: makeRetrieval(),
  advisory: {
    status: 'grounded',
    language: 'en',
    prediction_explanation: 'Preliminary model output suggests Early Blight.',
    uncertainty_notice: 'Consult an agricultural officer for confirmation.',
    advisory_summary: 'Concentric dark brown spots are documented on older tomato leaves.',
    observed_symptoms: ['Dark brown concentric rings'],
    evidence_based_recommendations: ['Monitor lower foliage closely.'],
    precautions: ['Not laboratory confirmed.'],
    unsupported_topics: [],
    cited_chunk_ids: ['chk_eb_1'],
  },
  citations: [
    {
      chunk_id: 'chk_eb_1',
      source_id: 'niphm_aesa_ipm_tomato_2014',
      source_title: 'AESA based IPM package for Tomato',
      section_or_page: 'page 50',
      source_url: 'https://niphm.gov.in/IPMPackages/Tomato-R.pdf',
    },
  ],
  safety_validation: {
    entry_guard_passed: true,
    entry_guard_reason: 'all_checks_passed',
    llm_called: true,
    provider_used: 'mock',
    output_safety_passed: true,
    output_safety_indicators: [],
    citations_verified: true,
    dropped_invalid_citations: [],
  },
  safety_notice: 'Decision support only.',
  ...overrides,
});

function renderApp(initialRoute = '/') {
  return render(
    <LanguageProvider>
      <DemoAuthProvider>
        <MemoryRouter initialEntries={[initialRoute]}>
          <AppLayout>
            <Routes>
              <Route path="/" element={<HomePage />} />
              <Route path="/dashboard" element={<HomePage />} />
              <Route path="/detect" element={<DetectPage />} />
              <Route path="/ask" element={<AskPage />} />
            </Routes>
          </AppLayout>
        </MemoryRouter>
      </DemoAuthProvider>
    </LanguageProvider>,
  );
}

function mockFetchOk(data: AdvisoryResponseData) {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ status: 'success', message: 'ok', data }),
    }),
  );
}

describe('KisanAI Frontend (Phase 5, Step 4)', () => {
  beforeEach(() => {
    window.localStorage.clear();
    vi.restoreAllMocks();
  });

  it('1. renders redesigned dashboard sidebar, hero, 6 quick service cards, weather and market cards', () => {
    renderApp('/');
    expect(screen.getByRole('heading', { name: /Welcome, Farmer Friends!/i })).toBeInTheDocument();
    expect(screen.getByText(/Smart Farming Guidance for Your Tomato Crop/i)).toBeInTheDocument();
    expect(screen.getByText('Quick Services')).toBeInTheDocument();
    expect(screen.getAllByText('Disease Detection').length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText('Government Schemes').length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText('Market Prices').length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText('Weather Information')).toBeInTheDocument();
    expect(screen.getAllByText('Farming Calendar').length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText('Farming Calculator')).toBeInTheDocument();
  });

  it('2. navigates cleanly between Home, Detect Disease, and Ask a Question', async () => {
    const user = userEvent.setup();
    renderApp('/');
    const nav = within(screen.getByRole('navigation', { name: 'Sidebar menu' }));
    await user.click(nav.getByRole('link', { name: 'Ask AI' }));
    expect(screen.getByRole('heading', { name: /Ask KisanAI – Your Farming Assistant/i })).toBeInTheDocument();
    await user.click(nav.getByRole('link', { name: 'Disease Detection' }));
    expect(screen.getByRole('heading', { level: 1, name: 'Detect Tomato Disease' })).toBeInTheDocument();
  });

  it('3. switches navigation and headings across English, Hindi, and Telugu', async () => {
    const user = userEvent.setup();
    renderApp('/');
    const langSelect = screen.getByLabelText('Language');
    await user.selectOptions(langSelect, 'hi');
    expect(screen.getByRole('heading', { name: /नमस्ते किसान मित्रों!/i })).toBeInTheDocument();
    await user.selectOptions(langSelect, 'te');
    expect(screen.getByRole('heading', { name: /నమస్తే రైతు మిత్రులారా!/i })).toBeInTheDocument();
  });

  it('4 & 5. validates upload format, previews valid image, and removes cleanly', async () => {
    const user = userEvent.setup({ applyAccept: false });
    renderApp('/detect');
    const input = document.querySelector('#detect-leaf-image-input') as HTMLInputElement;

    const badFile = new File(['hello'], 'notes.txt', { type: 'text/plain' });
    await user.upload(input, badFile);
    expect(screen.getByRole('alert')).toHaveTextContent(/Unsupported image format/i);

    const validFile = new File([new Uint8Array([137, 80, 78, 71])], 'leaf.png', { type: 'image/png' });
    await user.upload(input, validFile);
    expect(screen.getByAltText(/Selected tomato leaf preview/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Analyze & Predict Disease/i })).toBeEnabled();

    await user.click(screen.getByRole('button', { name: /Remove/i }));
    expect(screen.queryByAltText(/Selected tomato leaf preview/i)).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Analyze & Predict Disease/i })).toBeDisabled();
  });

  it('6 & 13. displays successful prediction, advisory sections, and real citation link', async () => {
    mockFetchOk(makeAdvisoryPayload());
    const user = userEvent.setup();
    renderApp('/detect');
    const input = document.querySelector('#detect-leaf-image-input') as HTMLInputElement;
    await user.upload(input, new File([new Uint8Array([1, 2, 3])], 'leaf.jpg', { type: 'image/jpeg' }));
    await user.click(screen.getByRole('button', { name: /Analyze & Predict Disease/i }));

    await waitFor(() => expect(screen.getByText('91.0%')).toBeInTheDocument());
    expect(screen.getAllByText('Early Blight').length).toBeGreaterThanOrEqual(2);
    expect(screen.getByText(/Concentric dark brown spots/i)).toBeInTheDocument();
    const link = screen.getByRole('link', { name: /Open source document/i });
    expect(link).toHaveAttribute('href', 'https://niphm.gov.in/IPMPackages/Tomato-R.pdf');
  });

  it('7. shows warning and withholds advisory for uncertain prediction', async () => {
    const payload = makeAdvisoryPayload({
      status: 'abstained_entry_guard',
      advisory: null,
      citations: [],
      retrieval: makeRetrieval({ results: [], result_count: 0, evidence_status: 'insufficient' }),
    });
    payload.disease_prediction!.uncertainty!.status = 'uncertain';
    payload.disease_prediction!.uncertainty!.is_reliable_for_advisory = false;
    payload.disease_prediction!.uncertainty!.reasons = ['Narrow margin between top classes.'];
    mockFetchOk(payload);

    const user = userEvent.setup();
    renderApp('/detect');
    await user.upload(
      document.querySelector('#detect-leaf-image-input') as HTMLInputElement,
      new File([new Uint8Array([1, 2])], 'leaf.png', { type: 'image/png' }),
    );
    await user.click(screen.getByRole('button', { name: /Analyze & Predict Disease/i }));

    await waitFor(() => expect(screen.getAllByText(/Uncertain/i).length).toBeGreaterThan(0));
    expect(screen.getByText(/Narrow margin between top classes/i)).toBeInTheDocument();
  });

  it('8. handles abstained prediction without confident diagnosis label', async () => {
    const payload = makeAdvisoryPayload({
      status: 'abstained_entry_guard',
      advisory: null,
      citations: [],
      retrieval: makeRetrieval({ results: [], result_count: 0, evidence_status: 'insufficient' }),
    });
    payload.disease_prediction!.uncertainty!.status = 'abstained';
    payload.disease_prediction!.uncertainty!.is_reliable_for_advisory = false;
    mockFetchOk(payload);

    const user = userEvent.setup();
    renderApp('/detect');
    await user.upload(
      document.querySelector('#detect-leaf-image-input') as HTMLInputElement,
      new File([new Uint8Array([1, 2])], 'leaf.png', { type: 'image/png' }),
    );
    await user.click(screen.getByRole('button', { name: /Analyze & Predict Disease/i }));

    await waitFor(() => expect(screen.getAllByText(/Abstained/i).length).toBeGreaterThan(0));
    expect(screen.getByText('Early Blight (?)')).toBeInTheDocument();
  });

  it('9 & 10. handles unsupported class and insufficient evidence safely', async () => {
    const payload = makeAdvisoryPayload({
      status: 'abstained_entry_guard',
      advisory: null,
      citations: [],
      retrieval: makeRetrieval({
        class_index: 2,
        class_name: 'Tomato___Late_blight',
        results: [],
        result_count: 0,
        evidence_status: 'insufficient',
        message: 'Approved local evidence unavailable for Late Blight.',
      }),
    });
    payload.disease_prediction!.prediction = {
      class_index: 2,
      class_name: 'Tomato___Late_blight',
      disease_name: 'Late Blight',
      confidence: 0.88,
    };
    mockFetchOk(payload);

    const user = userEvent.setup();
    renderApp('/detect');
    await user.upload(
      document.querySelector('#detect-leaf-image-input') as HTMLInputElement,
      new File([new Uint8Array([1, 2])], 'leaf.png', { type: 'image/png' }),
    );
    await user.click(screen.getByRole('button', { name: /Analyze & Predict Disease/i }));

    await waitFor(() =>
      expect(screen.getByText(/lacks sufficient approved evidence/i)).toBeInTheDocument(),
    );
    expect(screen.getByText(/No approved source excerpts matched this request/i)).toBeInTheDocument();
  });

  it('11. displays out-of-domain status cleanly on Ask a Question page', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => ({
          status: 'success',
          message: 'ood',
          data: {
            status: 'out_of_domain',
            language: 'en',
            question: 'How to configure Kubernetes?',
            category: 'Out of Domain',
            direct_answer: null,
            key_points: [],
            practical_recommendation: null,
            sources: [],
            safety_note: 'General guidance.',
            provider_used: 'gemini',
            model_used: 'gemini-2.5-flash',
            message: 'Please ask a question related to farming, crops, soil, weather, markets, or government schemes.',
          },
        }),
      }),
    );

    const user = userEvent.setup();
    renderApp('/ask');
    await user.type(screen.getByLabelText(/Your Agricultural Question/i), 'How to configure Kubernetes?');
    await user.click(screen.getByRole('button', { name: /Send/i }));

    await waitFor(() => expect(screen.getByText(/Outside Agriculture Scope/i)).toBeInTheDocument());
  });

  it('12. shows honest message when LLM provider is disabled', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => ({
          status: 'success',
          message: 'disabled',
          data: {
            status: 'provider_disabled',
            language: 'en',
            question: 'Early blight symptoms?',
            category: 'General Agriculture',
            direct_answer: null,
            key_points: [],
            practical_recommendation: null,
            sources: [],
            safety_note: 'General guidance.',
            provider_used: null,
            model_used: null,
            message: 'Gemini AI answer generation is not configured on the backend yet.',
          },
        }),
      }),
    );
    const user = userEvent.setup();
    renderApp('/ask');
    await user.type(screen.getByLabelText(/Your Agricultural Question/i), 'Early blight symptoms?');
    await user.click(screen.getByRole('button', { name: /Send/i }));

    await waitFor(() =>
      expect(screen.getByText(/Gemini AI Not Configured on Backend/i)).toBeInTheDocument(),
    );
  });

  it('14. surfaces backend HTTP error and timeout cleanly', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: false,
        status: 422,
        json: async () => ({
          status: 'error',
          error: 'Unprocessable Entity',
          detail: 'The uploaded image is too blurry.',
          status_code: 422,
        }),
      }),
    );
    const user = userEvent.setup();
    renderApp('/detect');
    await user.upload(
      document.querySelector('#detect-leaf-image-input') as HTMLInputElement,
      new File([new Uint8Array([1, 2])], 'blurry.png', { type: 'image/png' }),
    );
    await user.click(screen.getByRole('button', { name: /Analyze & Predict Disease/i }));
    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent(/too blurry/i));

    vi.stubGlobal(
      'fetch',
      vi.fn().mockRejectedValue(new DOMException('aborted', 'AbortError')),
    );
    await user.click(screen.getByRole('button', { name: /Analyze & Predict Disease/i }));
    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent(/timed out/i));
  });

  it('15. toggles accessible mobile navigation menu cleanly', () => {
    const { container } = renderApp('/');
    const btn = container.querySelector('.dash-mobile-btn') as HTMLButtonElement;
    expect(btn).toBeTruthy();
    expect(btn).toHaveAttribute('aria-label', 'Open navigation menu');
    fireEvent.click(btn);
    expect(btn).toHaveAttribute('aria-expanded', 'true');
    expect(container.querySelector('aside.dash-sidebar')).toHaveClass('open');
  });
});
