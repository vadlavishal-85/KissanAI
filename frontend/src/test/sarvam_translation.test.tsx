import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { MemoryRouter } from 'react-router-dom';
import { LanguageProvider, useLanguage } from '../context/LanguageContext';
import { AboutPage } from '../pages/AboutPage';
import { clearClientTranslationCache, translateTextsWithSarvam } from '../services/translationClient';

function LangProbe() {
  const { language, setLanguage } = useLanguage();
  return (
    <div>
      <span data-testid="active-lang">{language}</span>
      <button type="button" onClick={() => setLanguage('te')}>
        SetTE
      </button>
    </div>
  );
}

describe('Sarvam AI Frontend Translation & Persistence', () => {
  beforeEach(() => {
    clearClientTranslationCache();
    window.localStorage.clear();
    vi.restoreAllMocks();
  });

  it('persists selected language in localStorage and html lang attribute', async () => {
    const user = userEvent.setup();
    const { unmount } = render(
      <LanguageProvider>
        <LangProbe />
      </LanguageProvider>,
    );
    expect(screen.getByTestId('active-lang').textContent).toBe('en');
    await user.click(screen.getByRole('button', { name: 'SetTE' }));
    expect(window.localStorage.getItem('kisanai_language')).toBe('te');
    expect(document.documentElement.lang).toBe('te-IN');
    unmount();

    // Fresh mount retains Telugu across reload/navigation!
    render(
      <LanguageProvider>
        <LangProbe />
      </LanguageProvider>,
    );
    expect(screen.getByTestId('active-lang').textContent).toBe('te');
  });

  it('caches batch translations client-side and avoids duplicate API requests', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          status: 'success',
          message: 'ok',
          data: {
            status: 'translated',
            translations: ['టమాటా', 'బోయిన్‌పల్లి'],
            source_language_code: 'en-IN',
            target_language_code: 'te-IN',
            model_used: 'mayura:v1',
            cached_count: 0,
            translated_count: 2,
            failed_count: 0,
            message: 'ok',
          },
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      ),
    );

    const first = await translateTextsWithSarvam(['Tomato', 'Bowenpally'], 'te', 'en');
    expect(first.status).toBe('translated');
    expect(first.translations).toEqual(['టమాటా', 'బోయిన్‌పల్లి']);
    expect(fetchMock).toHaveBeenCalledTimes(1);

    // Second call uses client cache -> ZERO extra network calls!
    const second = await translateTextsWithSarvam(['Bowenpally', 'Tomato'], 'te', 'en');
    expect(second.status).toBe('translated');
    expect(second.translations).toEqual(['బోయిన్‌పల్లి', 'టమాటా']);
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it('never silently relabels English as Telugu when Sarvam translation fails', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          status: 'success',
          message: 'Sarvam AI rejected credentials.',
          data: {
            status: 'invalid_api_key',
            translations: [null],
            source_language_code: 'en-IN',
            target_language_code: 'te-IN',
            model_used: 'mayura:v1',
            cached_count: 0,
            translated_count: 0,
            failed_count: 1,
            message: 'Sarvam AI rejected the configured API key.',
          },
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      ),
    );

    const res = await translateTextsWithSarvam(['Early Blight'], 'te', 'en');
    expect(res.status).toBe('error');
    expect(res.translations).toEqual([null]);
    expect(res.errorMessage).toContain('API key');
  });

  it('translates disease tag labels on About page when Telugu is persisted', async () => {
    window.localStorage.setItem('kisanai_language', 'te');
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes('/api/health')) {
        return new Response(JSON.stringify({ status: 'healthy' }), { status: 200 });
      }
      return new Response(
        JSON.stringify({
          status: 'success',
          message: 'ok',
          data: {
            status: 'translated',
            translations: Array(10).fill('తెలుగు వ్యాధి'),
            source_language_code: 'en-IN',
            target_language_code: 'te-IN',
            model_used: 'mayura:v1',
            cached_count: 0,
            translated_count: 10,
            failed_count: 0,
            message: 'ok',
          },
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      );
    });

    render(
      <MemoryRouter>
        <LanguageProvider>
          <AboutPage />
        </LanguageProvider>
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getAllByText('తెలుగు వ్యాధి').length).toBeGreaterThanOrEqual(1);
    });
  });
});
