import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { LanguageProvider, useLanguage } from '../context/LanguageContext';
import { AskPage } from '../pages/AskPage';

describe('AskPage (General Farming Assistant /api/v1/ask)', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('renders farmer avatar, suggested chips, voice player, and populates input from chip', async () => {
    const user = userEvent.setup();
    render(
      <LanguageProvider>
        <AskPage />
      </LanguageProvider>,
    );

    expect(screen.getByRole('heading', { name: /Ask KisanAI – Your Farming Assistant/i })).toBeInTheDocument();
    expect(screen.getByText('KisanAI Farmer Assistant')).toBeInTheDocument();
    expect(screen.getByRole('region', { name: 'Voice assistant player' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Play' })).toBeDisabled();

    await user.click(screen.getByRole('button', { name: 'Crop rotation' }));
    expect(screen.getByLabelText('Your Agricultural Question')).toHaveValue('What is crop rotation?');
  });

  it('submits concise soil question to /api/v1/ask and displays direct answer, points, and advice without disease sections', async () => {
    const user = userEvent.setup();
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input);
      const method = (init?.method || 'GET').toUpperCase();
      if (url.includes('/api/v1/conversations') && method === 'GET') {
        return new Response(JSON.stringify({ status: 'success', message: 'ok', data: [] }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        });
      }
      return new Response(
        JSON.stringify({
          status: 'success',
          message: 'Answer generated successfully.',
          data: {
            status: 'answered',
            language: 'en',
            question: 'How should I prepare soil before planting tomatoes?',
            category: 'Soil Preparation',
            direct_answer: 'Loosen the soil deeply and mix in well-decomposed compost before planting.',
            key_points: ['Clear old weeds and debris.', 'Check drainage to avoid waterlogging.'],
            practical_recommendation: 'Get a soil test before deciding fertilizer quantities.',
            sources: [{ title: 'AI General Guidance (gemini / gemini-3.5-flash-lite)', url: null, source_type: 'ai_general' }],
            safety_note: 'General agricultural guidance only.',
            provider_used: 'gemini',
            model_used: 'gemini-3.5-flash-lite',
            message: 'ok',
          },
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      );
    });

    render(
      <LanguageProvider>
        <AskPage />
      </LanguageProvider>,
    );

    await user.type(screen.getByLabelText('Your Agricultural Question'), 'How should I prepare soil before planting tomatoes?');
    await user.click(screen.getByRole('button', { name: 'Send' }));

    await waitFor(() => {
      expect(screen.getByText(/Loosen the soil deeply/i)).toBeInTheDocument();
    });
    expect(queryContains(fetchMock, '/api/v1/ask')).toBe(true);
    expect(screen.queryByText(/Disease Identification/i)).not.toBeInTheDocument();
    expect(screen.getByText('Clear old weeds and debris.')).toBeInTheDocument();
    expect(screen.getByText(/Get a soil test/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Play' })).toBeEnabled();
  });

  function queryContains(mock: { mock: { calls: unknown[][] } }, needle: string): boolean {
    return mock.mock.calls.some((args) => String(args[0]).includes(needle));
  }

  it('shows honest Gemini not configured message and empty question validation', async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input);
      const method = (init?.method || 'GET').toUpperCase();
      if (url.includes('/api/v1/conversations') && method === 'GET') {
        return new Response(JSON.stringify({ status: 'success', message: 'ok', data: [] }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        });
      }
      return new Response(
        JSON.stringify({
          status: 'success',
          message: 'disabled',
          data: {
            status: 'provider_disabled',
            language: 'en',
            question: 'How often should I irrigate tomato plants?',
            category: 'General Agriculture',
            direct_answer: null,
            key_points: [],
            practical_recommendation: null,
            sources: [],
            safety_note: 'General guidance.',
            provider_used: null,
            model_used: null,
            message: 'Add LLM_PROVIDER=gemini and GEMINI_API_KEY in backend/.env.',
          },
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      );
    });

    render(
      <LanguageProvider>
        <AskPage />
      </LanguageProvider>,
    );

    await user.click(screen.getByRole('button', { name: 'Send' }));
    expect(screen.getByText(/Please enter a farming question first/i)).toBeInTheDocument();

    await user.type(screen.getByLabelText('Your Agricultural Question'), 'How often should I irrigate tomato plants?');
    await user.click(screen.getByRole('button', { name: 'Send' }));
    expect(await screen.findByText('Gemini AI Not Configured on Backend')).toBeInTheDocument();
  });

  it('translates Ask AI UI across English, Hindi, and Telugu', async () => {
    const user = userEvent.setup();

    function Switcher() {
      const { setLanguage } = useLanguage();
      return (
        <>
          <button type="button" onClick={() => setLanguage('hi')}>HI</button>
          <button type="button" onClick={() => setLanguage('te')}>TE</button>
          <AskPage />
        </>
      );
    }

    render(
      <LanguageProvider>
        <Switcher />
      </LanguageProvider>,
    );

    await user.click(screen.getByRole('button', { name: 'HI' }));
    expect(screen.getByRole('heading', { name: /KisanAI से पूछें – आपका कृषि सहायक/i })).toBeInTheDocument();
    expect(screen.getByText('मिट्टी की तैयारी')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'TE' }));
    expect(screen.getByRole('heading', { name: /KisanAI ను అడగండి – మీ వ్యవసాయ సహాయకుడు/i })).toBeInTheDocument();
    expect(screen.getByText('నేల తయారీ')).toBeInTheDocument();
  });
});
