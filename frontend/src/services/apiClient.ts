import type {
  APIResponse,
  AdvisoryResponseData,
  AdviseRequest,
  AnalyzeData,
  ErrorResponse,
  LanguageCode,
  PredictionData,
} from '../types/api';
import type {
  MarketCompareData,
  MarketFiltersData,
  MarketHistoryData,
  MarketPricesData,
} from '../types/market';
import type { SchemesListData, SchemeView } from '../types/schemes';

const DEFAULT_BASE_URL = 'http://127.0.0.1:8000';
const DEFAULT_TIMEOUT_MS = 30000;

export function getApiBaseUrl(): string {
  const raw = import.meta.env.VITE_API_BASE_URL || DEFAULT_BASE_URL;
  return raw.replace(/\/+$/, '');
}

function getTimeoutMs(): number {
  const parsed = Number(import.meta.env.VITE_API_TIMEOUT_MS);
  return Number.isFinite(parsed) && parsed > 0 ? parsed : DEFAULT_TIMEOUT_MS;
}

export class ApiClientError extends Error {
  public readonly statusCode: number;
  public readonly kind: 'http' | 'timeout' | 'network' | 'invalid';

  constructor(
    message: string,
    statusCode: number,
    kind: 'http' | 'timeout' | 'network' | 'invalid' = 'http',
  ) {
    super(message);
    this.name = 'ApiClientError';
    this.statusCode = statusCode;
    this.kind = kind;
  }
}

async function fetchJsonWithTimeout<T>(url: string, init: RequestInit): Promise<T> {
  const controller = new AbortController();
  const timeoutId = window.setTimeout(() => controller.abort(), getTimeoutMs());

  try {
    const response = await fetch(url, { ...init, signal: controller.signal });
    let payload: unknown;
    try {
      payload = await response.json();
    } catch {
      throw new ApiClientError('Server returned an unreadable response.', response.status, 'invalid');
    }

    if (!response.ok) {
      const err = payload as Partial<ErrorResponse>;
      const detail = err?.detail || err?.error || `Request failed with HTTP ${response.status}.`;
      throw new ApiClientError(detail, response.status, 'http');
    }

    const envelope = payload as APIResponse<T>;
    if (!envelope || envelope.data === null || envelope.data === undefined) {
      throw new ApiClientError('Server returned an empty payload.', response.status, 'invalid');
    }
    return envelope.data;
  } catch (error) {
    if (error instanceof ApiClientError) {
      throw error;
    }
    if (error instanceof DOMException && error.name === 'AbortError') {
      throw new ApiClientError('Request timed out.', 408, 'timeout');
    }
    throw new ApiClientError('Network error while connecting to KisanAI backend.', 0, 'network');
  } finally {
    window.clearTimeout(timeoutId);
  }
}

export function predictLeafImage(file: File): Promise<PredictionData> {
  const form = new FormData();
  form.append('file', file);
  return fetchJsonWithTimeout<PredictionData>(`${getApiBaseUrl()}/api/v1/predict`, {
    method: 'POST',
    body: form,
  });
}

export function analyzeLeafImage(
  file: File,
  query?: string,
  topK = 5,
): Promise<AnalyzeData> {
  const form = new FormData();
  form.append('file', file);
  if (query && query.trim()) {
    form.append('query', query.trim());
  }
  form.append('top_k', String(topK));
  return fetchJsonWithTimeout<AnalyzeData>(`${getApiBaseUrl()}/api/v1/analyze`, {
    method: 'POST',
    body: form,
  });
}

export function analyzeAndAdvise(
  file: File,
  language: LanguageCode,
  query?: string,
  topK = 5,
): Promise<AdvisoryResponseData> {
  const form = new FormData();
  form.append('file', file);
  if (query && query.trim()) {
    form.append('query', query.trim());
  }
  form.append('top_k', String(topK));
  form.append('language', language);
  return fetchJsonWithTimeout<AdvisoryResponseData>(
    `${getApiBaseUrl()}/api/v1/analyze-and-advise`,
    {
      method: 'POST',
      body: form,
    },
  );
}

export interface AskAIRequest {
  query: string;
  language: LanguageCode;
}

export type AskAIStatus =
  | 'answered'
  | 'provider_disabled'
  | 'provider_unavailable'
  | 'invalid_api_key'
  | 'rate_limited'
  | 'out_of_domain'
  | 'blocked_unsafe';

export interface AskAISource {
  title: string;
  url: string | null;
  source_type: 'live_api' | 'official_portal' | 'ai_general';
}

export interface AskAIResponseData {
  status: AskAIStatus;
  language: LanguageCode;
  question: string;
  category: string;
  direct_answer: string | null;
  key_points: string[];
  practical_recommendation: string | null;
  sources: AskAISource[];
  safety_note: string;
  provider_used: string | null;
  model_used: string | null;
  translation_status?: string | null;
  translation_provider?: string | null;
  translation_note?: string | null;
  message: string;
}

export function askGeneralQuestion(req: AskAIRequest): Promise<AskAIResponseData> {
  return fetchJsonWithTimeout<AskAIResponseData>(`${getApiBaseUrl()}/api/v1/ask`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(req),
  });
}

export function askAgriculturalQuestion(req: AdviseRequest): Promise<AdvisoryResponseData> {
  return fetchJsonWithTimeout<AdvisoryResponseData>(`${getApiBaseUrl()}/api/v1/advise`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(req),
  });
}

export interface SchemesQueryParams {
  language: LanguageCode;
  level?: 'all' | 'central' | 'telangana';
  category?: string;
  q?: string;
}

export function fetchSchemes(params: SchemesQueryParams): Promise<SchemesListData> {
  const qs = new URLSearchParams();
  qs.set('language', params.language);
  if (params.level && params.level !== 'all') qs.set('level', params.level);
  if (params.category && params.category !== 'all') qs.set('category', params.category);
  if (params.q && params.q.trim()) qs.set('q', params.q.trim());
  return fetchJsonWithTimeout<SchemesListData>(`${getApiBaseUrl()}/api/v1/schemes?${qs.toString()}`, {
    method: 'GET',
  });
}

export function fetchSchemeById(schemeId: string, language: LanguageCode): Promise<SchemeView> {
  const qs = new URLSearchParams({ language });
  return fetchJsonWithTimeout<SchemeView>(
    `${getApiBaseUrl()}/api/v1/schemes/${encodeURIComponent(schemeId)}?${qs.toString()}`,
    { method: 'GET' },
  );
}

export interface MarketPricesQueryParams {
  state?: string;
  commodity?: string;
  district?: string;
  market?: string;
  variety?: string;
  arrival_date?: string;
  sort_by?: string;
  sort_order?: 'asc' | 'desc';
  page?: number;
  page_size?: number;
}

export function fetchMarketFilters(): Promise<MarketFiltersData> {
  return fetchJsonWithTimeout<MarketFiltersData>(`${getApiBaseUrl()}/api/v1/market-prices/filters`, {
    method: 'GET',
  });
}

export function fetchMarketPrices(params: MarketPricesQueryParams): Promise<MarketPricesData> {
  const qs = new URLSearchParams();
  if (params.state) qs.set('state', params.state);
  if (params.commodity) qs.set('commodity', params.commodity);
  if (params.district) qs.set('district', params.district);
  if (params.market) qs.set('market', params.market);
  if (params.variety) qs.set('variety', params.variety);
  if (params.arrival_date) qs.set('arrival_date', params.arrival_date);
  if (params.sort_by) qs.set('sort_by', params.sort_by);
  if (params.sort_order) qs.set('sort_order', params.sort_order);
  if (params.page) qs.set('page', String(params.page));
  if (params.page_size) qs.set('page_size', String(params.page_size));
  return fetchJsonWithTimeout<MarketPricesData>(
    `${getApiBaseUrl()}/api/v1/market-prices?${qs.toString()}`,
    { method: 'GET' },
  );
}

export function fetchMarketCompare(params: {
  state: string;
  commodity: string;
  variety?: string;
  arrival_date?: string;
  markets?: string[];
}): Promise<MarketCompareData> {
  const qs = new URLSearchParams();
  qs.set('state', params.state);
  qs.set('commodity', params.commodity);
  if (params.variety) qs.set('variety', params.variety);
  if (params.arrival_date) qs.set('arrival_date', params.arrival_date);
  if (params.markets && params.markets.length > 0) qs.set('markets', params.markets.join(','));
  return fetchJsonWithTimeout<MarketCompareData>(
    `${getApiBaseUrl()}/api/v1/market-prices/compare?${qs.toString()}`,
    { method: 'GET' },
  );
}

export function fetchMarketHistory(params: {
  state: string;
  commodity: string;
  market?: string;
  variety?: string;
  days?: 7 | 30;
}): Promise<MarketHistoryData> {
  const qs = new URLSearchParams();
  qs.set('state', params.state);
  qs.set('commodity', params.commodity);
  if (params.market) qs.set('market', params.market);
  if (params.variety) qs.set('variety', params.variety);
  qs.set('days', String(params.days ?? 7));
  return fetchJsonWithTimeout<MarketHistoryData>(
    `${getApiBaseUrl()}/api/v1/market-prices/history?${qs.toString()}`,
    { method: 'GET' },
  );
}

export async function checkBackendHealth(): Promise<{
  status: string;
  application?: string;
  version?: string;
}> {
  const controller = new AbortController();
  const timeoutId = window.setTimeout(() => controller.abort(), getTimeoutMs());
  try {
    const response = await fetch(`${getApiBaseUrl()}/api/health`, {
      method: 'GET',
      signal: controller.signal,
    });
    if (!response.ok) {
      throw new ApiClientError(`Health check failed with HTTP ${response.status}.`, response.status, 'http');
    }
    const payload = (await response.json()) as {
      status?: string;
      application?: string;
      version?: string;
    };
    if (!payload || !payload.status) {
      throw new ApiClientError('Health endpoint returned an unexpected payload.', response.status, 'invalid');
    }
    return {
      status: payload.status,
      application: payload.application,
      version: payload.version,
    };
  } catch (error) {
    if (error instanceof ApiClientError) throw error;
    if (error instanceof DOMException && error.name === 'AbortError') {
      throw new ApiClientError('Request timed out.', 408, 'timeout');
    }
    throw new ApiClientError('Network error while connecting to KisanAI backend.', 0, 'network');
  } finally {
    window.clearTimeout(timeoutId);
  }
}
