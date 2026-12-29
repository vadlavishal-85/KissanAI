import { Pause, Play, RotateCcw, Square, Volume2, VolumeX } from 'lucide-react';
import { formatPlaybackTime } from '../services/avatarProvider';
import type { LanguageCode } from '../types/api';

const WAVE_HEIGHTS = [8, 13, 18, 10, 22, 14, 24, 16, 11, 20, 15, 22, 9, 17, 13, 19, 10, 15, 11, 8];
const SPEEDS = [0.75, 1.0, 1.25, 1.5];
const LANG_LABEL: Record<LanguageCode, string> = {
  en: 'English',
  hi: 'हिंदी',
  te: 'తెలుగు',
};

interface AskVoicePlayerProps {
  hasContent: boolean;
  speaking: boolean;
  paused: boolean;
  elapsedSeconds: number;
  estimatedSeconds: number;
  volume: number;
  muted: boolean;
  rate: number;
  language: LanguageCode;
  voiceWarning: string | null;
  onPlay: () => void;
  onTogglePause: () => void;
  onStop: () => void;
  onReplay: () => void;
  onVolumeChange: (val: number) => void;
  onToggleMute: () => void;
  onRateChange: (rate: number) => void;
}

export function AskVoicePlayer({
  hasContent,
  speaking,
  paused,
  elapsedSeconds,
  estimatedSeconds,
  volume,
  muted,
  rate,
  language,
  voiceWarning,
  onPlay,
  onTogglePause,
  onStop,
  onReplay,
  onVolumeChange,
  onToggleMute,
  onRateChange,
}: AskVoicePlayerProps) {
  const isActivelyTalking = speaking && !paused;

  return (
    <div>
      <div className="ask-voice-player" role="region" aria-label="Voice assistant player">
        {!speaking ? (
          <button
            type="button"
            className="ask-vp-circle-btn"
            aria-label="Play"
            title="Play answer"
            disabled={!hasContent}
            onClick={onPlay}
          >
            <Play size={18} aria-hidden="true" />
          </button>
        ) : (
          <button
            type="button"
            className="ask-vp-circle-btn"
            aria-label={paused ? 'Resume' : 'Pause'}
            title={paused ? 'Resume' : 'Pause'}
            onClick={onTogglePause}
          >
            {paused ? <Play size={18} aria-hidden="true" /> : <Pause size={18} aria-hidden="true" />}
          </button>
        )}

        <button
          type="button"
          className="ask-vp-sm-btn"
          aria-label="Stop"
          title="Stop"
          disabled={!speaking}
          onClick={onStop}
        >
          <Square size={13} aria-hidden="true" />
        </button>

        <button
          type="button"
          className="ask-vp-sm-btn"
          aria-label="Replay"
          title="Replay"
          disabled={!hasContent}
          onClick={onReplay}
        >
          <RotateCcw size={14} aria-hidden="true" />
        </button>

        <div
          className={`ask-vp-waveform ${isActivelyTalking ? 'active' : ''}`}
          aria-hidden="true"
        >
          {WAVE_HEIGHTS.map((h, i) => (
            <span
              key={i}
              className="ask-vp-bar"
              style={{
                height: `${h}px`,
                animationDelay: `${(i % 6) * 0.12}s`,
              }}
            />
          ))}
        </div>

        <span className="ask-vp-time" aria-live="off">
          {formatPlaybackTime(elapsedSeconds)} / {formatPlaybackTime(estimatedSeconds)}
        </span>

        <div className="ask-vp-vol">
          <button
            type="button"
            className="ask-vp-sm-btn"
            aria-label={muted ? 'Unmute' : 'Mute'}
            onClick={onToggleMute}
          >
            {muted || volume === 0 ? <VolumeX size={14} /> : <Volume2 size={14} />}
          </button>
          <input
            type="range"
            aria-label="Volume"
            min="0"
            max="1"
            step="0.05"
            value={muted ? 0 : volume}
            onChange={(e) => onVolumeChange(Number(e.target.value))}
          />
        </div>

        <select
          className="ask-vp-speed"
          aria-label="Playback speed"
          value={rate}
          onChange={(e) => onRateChange(Number(e.target.value))}
        >
          {SPEEDS.map((s) => (
            <option key={s} value={s}>
              {s.toFixed(2).replace(/\.00$/, '.0')}×
            </option>
          ))}
        </select>

        <span className="ask-vp-lang-badge">{LANG_LABEL[language]}</span>
      </div>

      {voiceWarning && (
        <p
          role="status"
          style={{
            margin: '0.4rem 0 0',
            fontSize: '0.78rem',
            color: '#92400e',
            background: '#fffbeb',
            border: '1px solid #fde68a',
            borderRadius: 10,
            padding: '0.35rem 0.65rem',
          }}
        >
          {voiceWarning}
        </p>
      )}
    </div>
  );
}
