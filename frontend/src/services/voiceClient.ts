import type { APIResponse, LanguageCode } from '../types/api';
import { getApiBaseUrl } from './apiClient';

const LANG_TO_BCP47: Record<LanguageCode, string> = {
  en: 'en-IN',
  hi: 'hi-IN',
  te: 'te-IN',
};

export interface STTResponseData {
  status: string;
  transcript: string | null;
  language_code: string;
  detected_language: string | null;
  model_used: string | null;
  message: string;
}

export interface TTSResponseData {
  status: string;
  audio_base64: string | null;
  audio_mime: string;
  language_code: string;
  model_used: string | null;
  speaker_used: string | null;
  cached: boolean;
  message: string;
}

export interface VoiceStatusData {
  configured: boolean;
  stt_provider: string;
  stt_model: string;
  tts_provider: string;
  tts_model: string;
  tts_speaker: string;
  supported_languages: string[];
}

// Client-side TTS audio cache so Replay/Play never calls Sarvam twice for the same answer.
const ttsAudioCache = new Map<string, string>();

export function clearVoiceClientCache(): void {
  ttsAudioCache.clear();
}

export function cleanTextForSpeech(text: string): string {
  return (text || '')
    .replace(/https?:\/\/\S+/g, '')
    .replace(/\b(Tomato___[A-Za-z0-9_]+|chk_[a-f0-9]+|src_[a-z0-9_]+)\b/g, '')
    .replace(/[`*_#>]+/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

export function base64ToBlobUrl(base64: string, mime = 'audio/wav'): string {
  const binary = atob(base64);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) {
    bytes[i] = binary.charCodeAt(i);
  }
  const blob = new Blob([bytes], { type: mime });
  return URL.createObjectURL(blob);
}

export async function fetchVoiceStatus(): Promise<VoiceStatusData> {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/voice/status`);
  if (!res.ok) throw new Error(`Voice status failed (HTTP ${res.status})`);
  const env = (await res.json()) as APIResponse<VoiceStatusData>;
  if (!env.data) throw new Error('Empty voice status response.');
  return env.data;
}

export async function transcribeAudioWithSarvam(
  audioBlob: Blob,
  language: LanguageCode,
  filename = 'recording.webm',
): Promise<STTResponseData> {
  const form = new FormData();
  form.append('file', audioBlob, filename);
  form.append('language', LANG_TO_BCP47[language]);

  const controller = new AbortController();
  const timeoutId = window.setTimeout(() => controller.abort(), 35000);
  try {
    const res = await fetch(`${getApiBaseUrl()}/api/v1/voice/stt`, {
      method: 'POST',
      body: form,
      signal: controller.signal,
    });
    if (!res.ok) {
      throw new Error(`Speech recognition failed (HTTP ${res.status}).`);
    }
    const env = (await res.json()) as APIResponse<STTResponseData>;
    if (!env.data) {
      throw new Error('Empty speech recognition response.');
    }
    return env.data;
  } finally {
    window.clearTimeout(timeoutId);
  }
}

export async function synthesizeSpeechWithSarvam(
  text: string,
  language: LanguageCode,
  pace = 1.0,
): Promise<TTSResponseData> {
  const cleaned = cleanTextForSpeech(text);
  const langCode = LANG_TO_BCP47[language];
  const cacheKey = `${langCode}|${pace.toFixed(2)}|${cleaned}`;
  const hit = ttsAudioCache.get(cacheKey);
  if (hit) {
    return {
      status: 'ok',
      audio_base64: hit,
      audio_mime: 'audio/wav',
      language_code: langCode,
      model_used: 'bulbul:v3',
      speaker_used: 'shubh',
      cached: true,
      message: 'Returned audio from browser cache.',
    };
  }

  const controller = new AbortController();
  const timeoutId = window.setTimeout(() => controller.abort(), 35000);
  try {
    const res = await fetch(`${getApiBaseUrl()}/api/v1/voice/tts`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text: cleaned, language: langCode, pace }),
      signal: controller.signal,
    });
    if (!res.ok) {
      throw new Error(`Text-to-speech failed (HTTP ${res.status}).`);
    }
    const env = (await res.json()) as APIResponse<TTSResponseData>;
    if (!env.data) {
      throw new Error('Empty text-to-speech response.');
    }
    if (env.data.status === 'ok' && env.data.audio_base64) {
      ttsAudioCache.set(cacheKey, env.data.audio_base64);
    }
    return env.data;
  } finally {
    window.clearTimeout(timeoutId);
  }
}
