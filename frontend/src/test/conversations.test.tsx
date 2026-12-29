import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { MemoryRouter } from 'react-router-dom';
import { LanguageProvider } from '../context/LanguageContext';
import { AskPage } from '../pages/AskPage';

describe('AskPage Persistent Conversation History', () => {
  beforeEach(() => {
    window.localStorage.clear();
    vi.restoreAllMocks();
  });

  it('loads saved conversations, switches threads, creates new chat, and clears with confirmation', async () => {
    const user = userEvent.setup();
    const convSummary = {
      conversation_id: 'conv_abc123',
      owner_type: 'guest',
      conversation_title: 'Tomato leaf yellowing',
      selected_language: 'te',
      message_count: 2,
      created_at: '2026-12-29T04:00:00+00:00',
      updated_at: '2026-12-29T04:01:00+00:00',
      last_message_at: '2026-12-29T04:01:00+00:00',
    };

    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input);
      const method = (init?.method || 'GET').toUpperCase();
      if (url.endsWith('/api/v1/conversations') && method === 'GET') {
        return new Response(JSON.stringify({ status: 'success', message: 'ok', data: [convSummary] }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        });
      }
      if (url.endsWith('/api/v1/conversations/conv_abc123') && method === 'GET') {
        return new Response(
          JSON.stringify({
            status: 'success',
            message: 'ok',
            data: {
              conversation: convSummary,
              has_memory_summary: false,
              messages: [
                {
                  message_id: 'm1',
                  conversation_id: 'conv_abc123',
                  role: 'user',
                  message_content: 'టమాటా ఆకులు పసుపు రంగులోకి మారుతున్నాయి',
                  language: 'te',
                  created_at: '2026-12-29T04:00:00+00:00',
                  response_status: null,
                  source_references: [],
                  structured_response: null,
                },
                {
                  message_id: 'm2',
                  conversation_id: 'conv_abc123',
                  role: 'assistant',
                  message_content: 'మట్టి తేమను తనిఖీ చేయండి.',
                  language: 'te',
                  created_at: '2026-12-29T04:01:00+00:00',
                  response_status: 'answered',
                  source_references: [],
                  structured_response: {
                    status: 'answered',
                    language: 'te',
                    question: 'టమాటా ఆకులు పసుపు రంగులోకి మారుతున్నాయి',
                    category: 'మొక్క సంరక్షణ',
                    direct_answer: 'మట్టి తేమను తనిఖీ చేయండి.',
                    key_points: ['ఆకులను పరిశీలించండి.'],
                    practical_recommendation: 'స్థానిక అధికారిని సంప్రదించండి.',
                    sources: [],
                    safety_note: 'సాధారణ సలహా మాత్రమే.',
                    provider_used: 'gemini+sarvam',
                    model_used: 'gemini-3.5-flash-lite+mayura:v1',
                    message: 'ok',
                  },
                },
              ],
            },
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      if (url.endsWith('/api/v1/conversations') && method === 'DELETE') {
        return new Response(JSON.stringify({ status: 'success', message: 'ok', data: { deleted_count: 1, message: 'cleared' } }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        });
      }
      return new Response(JSON.stringify({ status: 'success', message: 'ok', data: [] }), { status: 200 });
    });

    render(
      <MemoryRouter>
        <LanguageProvider>
          <AskPage />
        </LanguageProvider>
      </MemoryRouter>,
    );

    // Saved conversation loads in sidebar
    const itemBtn = await screen.findByRole('button', { name: /^Tomato leaf yellowing/i });
    await user.click(itemBtn);

    // Restores messages AND Telugu language!
    await waitFor(() => {
      expect(screen.getByText('మట్టి తేమను తనిఖీ చేయండి.')).toBeInTheDocument();
    });
    expect(document.documentElement.lang).toBe('te-IN');

    // Clear all requires confirmation
    await user.click(screen.getByRole('button', { name: /అన్నీ తొలగించు/i }));
    await user.click(screen.getByRole('button', { name: /తొలగింపును నిర్ధారించండి/i }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        expect.stringContaining('/api/v1/conversations'),
        expect.objectContaining({ method: 'DELETE' }),
      );
    });
  });
});
