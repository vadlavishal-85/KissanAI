/**
 * Provider-independent Talking Avatar interface for KisanAI Ask AI.
 *
 * Current active mode: `browser_speech_fallback` (zero paid API keys required).
 * - Uses browser Web Speech Synthesis for audio playback in English/Hindi/Telugu
 *   (warns explicitly when a matching OS/browser voice is not installed).
 * - Animates audio-reactive green sound waves and a subtle talking indicator ring
 *   around the real farmer photograph while audio plays.
 * - Does NOT claim photorealistic neural lip-sync in fallback mode.
 *
 * Future external lip-sync providers (D-ID, HeyGen, self-hosted Wav2Lip/SadTalker)
 * can implement `TalkingAvatarProvider` behind a backend proxy without exposing keys.
 */

import type { LanguageCode } from '../types/api';

export type AvatarMode = 'browser_speech_fallback' | 'external_lipsync';

export interface AvatarSpeakRequest {
  text: string;
  language: LanguageCode;
  rate: number;
  volume: number;
}

export interface TalkingAvatarProvider {
  readonly id: string;
  readonly mode: AvatarMode;
  readonly supportsNeuralLipSync: boolean;
  readonly requiresExternalApi: boolean;
  speakDescription: string;
}

export const ACTIVE_AVATAR_PROVIDER: TalkingAvatarProvider = {
  id: 'browser-speech-audio-reactive',
  mode: 'browser_speech_fallback',
  supportsNeuralLipSync: false,
  requiresExternalApi: false,
  speakDescription:
    'Browser Speech Synthesis playback with audio-reactive speaking indicator and sound waves. ' +
    'True photorealistic audio-driven lip-sync requires an external talking-avatar API ' +
    '(e.g., D-ID, HeyGen, or self-hosted Wav2Lip/SadTalker) configured on the backend.',
};

export function estimateSpeechDurationSeconds(text: string, rate: number): number {
  const words = text
    .trim()
    .split(/\s+/)
    .filter(Boolean).length;
  if (words === 0) return 0;
  // Average ~135 words/min at 1.0x rate (conservative for EN/HI/TE clarity).
  const baseSeconds = (words / 135) * 60;
  return Math.max(2, Math.round(baseSeconds / Math.max(0.5, rate)));
}

export function formatPlaybackTime(seconds: number): string {
  const safe = Math.max(0, Math.floor(seconds));
  const mins = Math.floor(safe / 60);
  const secs = safe % 60;
  return `${mins}:${String(secs).padStart(2, '0')}`;
}
