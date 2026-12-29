import type { APIResponse, LanguageCode } from '../types/api';
import { getApiBaseUrl, type AskAIResponseData, type AskAISource } from './apiClient';

const GUEST_SESSION_KEY = 'kisanai_guest_session_id';
const ACTIVE_CONV_KEY = 'kisanai_active_conversation_id';

export function getOrCreateGuestSessionId(): string {
  if (typeof window === 'undefined') return 'guest_ssr_session_0001';
  try {
    const existing = window.localStorage.getItem(GUEST_SESSION_KEY);
    if (existing && /^[A-Za-z0-9_-]{12,128}$/.test(existing)) {
      return existing;
    }
    const generated =
      typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
        ? `gst_${crypto.randomUUID().replace(/-/g, '')}`
        : `gst_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 14)}`;
    window.localStorage.setItem(GUEST_SESSION_KEY, generated);
    return generated;
  } catch {
    return `gst_${Date.now().toString(36)}_fallback_mem`;
  }
}

export function getStoredActiveConversationId(): string | null {
  try {
    return window.localStorage.getItem(ACTIVE_CONV_KEY);
  } catch {
    return null;
  }
}

export function setStoredActiveConversationId(id: string | null): void {
  try {
    if (id) window.localStorage.setItem(ACTIVE_CONV_KEY, id);
    else window.localStorage.removeItem(ACTIVE_CONV_KEY);
  } catch {
    // Ignore storage errors
  }
}

export interface ConversationSummary {
  conversation_id: string;
  owner_type: 'guest' | 'farmer';
  conversation_title: string;
  selected_language: LanguageCode;
  message_count: number;
  created_at: string;
  updated_at: string;
  last_message_at: string | null;
}

export interface ConversationMessageView {
  message_id: string;
  conversation_id: string;
  role: 'user' | 'assistant';
  message_content: string;
  language: LanguageCode;
  created_at: string;
  response_status: string | null;
  source_references: AskAISource[];
  structured_response: AskAIResponseData | null;
}

export interface ConversationDetailData {
  conversation: ConversationSummary;
  messages: ConversationMessageView[];
  has_memory_summary: boolean;
}

export interface SendMessageResponseData {
  conversation: ConversationSummary;
  user_message: ConversationMessageView;
  assistant_message: ConversationMessageView;
  response: AskAIResponseData;
}

function sessionHeaders(): HeadersInit {
  return {
    'Content-Type': 'application/json',
    'X-Guest-Session-Id': getOrCreateGuestSessionId(),
  };
}

async function reqJson<T>(url: string, init: RequestInit): Promise<T> {
  const res = await fetch(url, init);
  if (!res.ok) {
    throw new Error(`HTTP ${res.status}`);
  }
  const env = (await res.json()) as APIResponse<T>;
  if (env.data === null || env.data === undefined) {
    throw new Error('Empty response payload');
  }
  return env.data;
}

export function createConversationApi(language: LanguageCode, title?: string): Promise<ConversationSummary> {
  return reqJson<ConversationSummary>(`${getApiBaseUrl()}/api/v1/conversations`, {
    method: 'POST',
    headers: sessionHeaders(),
    body: JSON.stringify({ language, ...(title ? { title } : {}) }),
  });
}

export function listConversationsApi(search?: string): Promise<ConversationSummary[]> {
  const qs = search && search.trim() ? `?q=${encodeURIComponent(search.trim())}` : '';
  return reqJson<ConversationSummary[]>(`${getApiBaseUrl()}/api/v1/conversations${qs}`, {
    method: 'GET',
    headers: sessionHeaders(),
  });
}

export function getConversationDetailApi(conversationId: string): Promise<ConversationDetailData> {
  return reqJson<ConversationDetailData>(
    `${getApiBaseUrl()}/api/v1/conversations/${encodeURIComponent(conversationId)}`,
    {
      method: 'GET',
      headers: sessionHeaders(),
    },
  );
}

export function sendConversationMessageApi(
  conversationId: string,
  query: string,
  language: LanguageCode,
): Promise<SendMessageResponseData> {
  return reqJson<SendMessageResponseData>(
    `${getApiBaseUrl()}/api/v1/conversations/${encodeURIComponent(conversationId)}/messages`,
    {
      method: 'POST',
      headers: sessionHeaders(),
      body: JSON.stringify({ query, language }),
    },
  );
}

export function deleteConversationApi(conversationId: string): Promise<{ deleted_count: number }> {
  return reqJson<{ deleted_count: number }>(
    `${getApiBaseUrl()}/api/v1/conversations/${encodeURIComponent(conversationId)}`,
    {
      method: 'DELETE',
      headers: sessionHeaders(),
    },
  );
}

export function clearAllConversationsApi(): Promise<{ deleted_count: number }> {
  return reqJson<{ deleted_count: number }>(`${getApiBaseUrl()}/api/v1/conversations`, {
    method: 'DELETE',
    headers: sessionHeaders(),
  });
}
