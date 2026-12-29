import type { APIResponse, LanguageCode } from '../types/api';
import { getApiBaseUrl } from './apiClient';

export type FrontendTranslationStatus =
  | 'idle'
  | 'loading'
  | 'translated'
  | 'unchanged'
  | 'error';

export interface BatchTranslateResponseData {
  status: string;
  translations: Array<string | null>;
  source_language_code: string;
  target_language_code: string;
  model_used: string | null;
  cached_count: number;
  translated_count: number;
  failed_count: number;
  message: string;
}

export interface TranslateStatusData {
  configured: boolean;
  provider: string;
  model: string;
  supported_languages: string[];
}

const LANG_TO_SARVAM: Record<LanguageCode, string> = {
  en: 'en-IN',
  hi: 'hi-IN',
  te: 'te-IN',
};

// Client-side memory cache keyed by "src|tgt|text" to eliminate redundant API calls
// when navigating across pages or toggling languages.
const clientCache = new Map<string, string>();
const inFlight = new Map<string, Promise<BatchTranslateResponseData>>();

export function clearClientTranslationCache(): void {
  clientCache.clear();
  inFlight.clear();
}

export function getCachedTranslation(
  text: string,
  source: LanguageCode,
  target: LanguageCode,
): string | undefined {
  if (source === target) return text;
  return clientCache.get(`${LANG_TO_SARVAM[source]}|${LANG_TO_SARVAM[target]}|${text}`);
}

export async function fetchTranslateStatus(): Promise<TranslateStatusData> {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/translate/status`);
  if (!res.ok) {
    throw new Error(`HTTP ${res.status}`);
  }
  const env = (await res.json()) as APIResponse<TranslateStatusData>;
  if (!env.data) throw new Error('Empty status payload');
  return env.data;
}

export async function translateTextsWithSarvam(
  texts: string[],
  target: LanguageCode,
  source: LanguageCode = 'en',
): Promise<{
  translations: Array<string | null>;
  status: FrontendTranslationStatus;
  errorMessage: string | null;
}> {
  if (texts.length === 0 || source === target) {
    return { translations: [...texts], status: 'unchanged', errorMessage: null };
  }

  const srcCode = LANG_TO_SARVAM[source];
  const tgtCode = LANG_TO_SARVAM[target];
  const out: Array<string | null> = texts.map(() => null);
  const missingTexts: string[] = [];
  const missingIndices = new Map<string, number[]>();

  texts.forEach((raw, idx) => {
    const trimmed = raw.trim();
    if (!trimmed) {
      out[idx] = raw;
      return;
    }
    const cached = clientCache.get(`${srcCode}|${tgtCode}|${trimmed}`);
    if (cached !== undefined) {
      out[idx] = cached;
      return;
    }
    const list = missingIndices.get(trimmed) || [];
    if (list.length === 0) missingTexts.push(trimmed);
    list.push(idx);
    missingIndices.set(trimmed, list);
  });

  if (missingTexts.length === 0) {
    return { translations: out, status: 'translated', errorMessage: null };
  }

  const errors: string[] = [];
  // Respect backend's 40-item batch cap cleanly.
  for (let offset = 0; offset < missingTexts.length; offset += 40) {
    const slice = missingTexts.slice(offset, offset + 40);
    const flightKey = `${srcCode}|${tgtCode}|${slice.join('\u0001')}`;

    let promise = inFlight.get(flightKey);
    if (!promise) {
      promise = fetch(`${getApiBaseUrl()}/api/v1/translate/batch`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          texts: slice,
          source_language: srcCode,
          target_language: tgtCode,
        }),
      })
        .then(async (res) => {
          if (!res.ok) {
            throw new Error(`Translation request failed (HTTP ${res.status}).`);
          }
          const env = (await res.json()) as APIResponse<BatchTranslateResponseData>;
          if (!env.data) {
            throw new Error('Empty translation response.');
          }
          return env.data;
        })
        .finally(() => {
          inFlight.delete(flightKey);
        });
      inFlight.set(flightKey, promise);
    }

    try {
      const data = await promise;
      slice.forEach((orig, j) => {
        const tr = data.translations[j];
        if (tr !== null && tr !== undefined) {
          clientCache.set(`${srcCode}|${tgtCode}|${orig}`, tr);
          for (const idx of missingIndices.get(orig) || []) {
            out[idx] = tr;
          }
        }
      });
      if (data.status !== 'translated' && data.status !== 'unchanged' && data.message) {
        errors.push(data.message);
      }
    } catch (err) {
      errors.push(
        err instanceof Error
          ? err.message
          : 'Sarvam AI translation service could not be reached.',
      );
    }
  }

  const anyNull = out.some((x) => x === null);
  if (anyNull) {
    return {
      translations: out,
      status: 'error',
      errorMessage:
        errors[0] ||
        'Some items could not be translated by Sarvam AI. Original text is shown without relabeling.',
    };
  }
  return { translations: out, status: 'translated', errorMessage: null };
}
