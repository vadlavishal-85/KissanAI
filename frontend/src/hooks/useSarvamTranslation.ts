import { useEffect, useMemo, useState } from 'react';
import {
  getCachedTranslation,
  translateTextsWithSarvam,
  type FrontendTranslationStatus,
} from '../services/translationClient';
import type { LanguageCode } from '../types/api';

/**
 * Translate a flat dictionary of dynamic English strings via Sarvam AI whenever
 * `targetLanguage` differs from `sourceLanguage`.
 *
 * Guarantees:
 * - Uses client-side caching so repeated renders/navigation never re-call Sarvam.
 * - Never silently pretends English text is Hindi or Telugu on failure: exposes `status='error'`
 *   and `errorMessage` explicitly.
 */
export function useSarvamTranslation(
  entries: Record<string, string>,
  targetLanguage: LanguageCode,
  sourceLanguage: LanguageCode = 'en',
): {
  translated: Record<string, string>;
  status: FrontendTranslationStatus;
  errorMessage: string | null;
  getText: (key: string, fallback?: string) => string;
} {
  // Stable content signature avoids re-running effect on identical objects.
  const signature = useMemo(() => {
    const keys = Object.keys(entries).sort();
    return `${sourceLanguage}>${targetLanguage}|` + keys.map((k) => `${k}=${entries[k]}`).join('\u0002');
  }, [entries, sourceLanguage, targetLanguage]);

  const [state, setState] = useState<{
    signature: string;
    map: Record<string, string>;
    status: FrontendTranslationStatus;
    errorMessage: string | null;
  }>({
    signature: '',
    map: {},
    status: sourceLanguage === targetLanguage ? 'unchanged' : 'idle',
    errorMessage: null,
  });

  useEffect(() => {
    const keys = Object.keys(entries);
    if (keys.length === 0 || sourceLanguage === targetLanguage) {
      setState({
        signature,
        map: {},
        status: 'unchanged',
        errorMessage: null,
      });
      return;
    }

    // Fast path: if every non-empty string is already cached, resolve synchronously!
    const syncMap: Record<string, string> = {};
    let allCached = true;
    for (const k of keys) {
      const val = entries[k] || '';
      if (!val.trim()) continue;
      const hit = getCachedTranslation(val.trim(), sourceLanguage, targetLanguage);
      if (hit !== undefined) {
        syncMap[k] = hit;
      } else {
        allCached = false;
      }
    }
    if (allCached) {
      setState({
        signature,
        map: syncMap,
        status: 'translated',
        errorMessage: null,
      });
      return;
    }

    let cancelled = false;
    setState((prev) => ({
      signature,
      map: prev.signature === signature ? prev.map : syncMap,
      status: 'loading',
      errorMessage: null,
    }));

    const texts = keys.map((k) => entries[k] || '');
    void translateTextsWithSarvam(texts, targetLanguage, sourceLanguage).then((res) => {
      if (cancelled) return;
      const nextMap: Record<string, string> = {};
      keys.forEach((k, i) => {
        const val = res.translations[i];
        if (val !== null && val !== undefined) {
          nextMap[k] = val;
        }
      });
      setState({
        signature,
        map: nextMap,
        status: res.status,
        errorMessage: res.errorMessage,
      });
    });

    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [signature]);

  const activeMap = state.signature === signature ? state.map : {};
  const activeStatus =
    sourceLanguage === targetLanguage
      ? 'unchanged'
      : state.signature === signature
        ? state.status
        : 'idle';
  const activeErr = state.signature === signature ? state.errorMessage : null;

  const getText = (key: string, fallback = '') => {
    if (sourceLanguage === targetLanguage) return entries[key] ?? fallback;
    return activeMap[key] ?? entries[key] ?? fallback;
  };

  return {
    translated: activeMap,
    status: activeStatus,
    errorMessage: activeErr,
    getText,
  };
}
