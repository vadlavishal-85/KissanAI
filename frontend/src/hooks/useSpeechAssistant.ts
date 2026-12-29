import { useCallback, useEffect, useRef, useState } from 'react';
import type { LanguageCode } from '../types/api';

const LANG_TO_BCP47: Record<LanguageCode, string> = {
  en: 'en-IN',
  hi: 'hi-IN',
  te: 'te-IN',
};

const LANG_PREFIX: Record<LanguageCode, string> = {
  en: 'en',
  hi: 'hi',
  te: 'te',
};

export interface SpeechSynthesisState {
  supported: boolean;
  speaking: boolean;
  paused: boolean;
  notice: string | null;
  activeLang: LanguageCode | null;
  speak: (text: string, lang: LanguageCode) => void;
  togglePause: () => void;
  stop: () => void;
}

export function useSpeechSynthesis(): SpeechSynthesisState {
  const supported =
    typeof window !== 'undefined' &&
    'speechSynthesis' in window &&
    typeof SpeechSynthesisUtterance !== 'undefined';

  const [speaking, setSpeaking] = useState(false);
  const [paused, setPaused] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [activeLang, setActiveLang] = useState<LanguageCode | null>(null);

  const stop = useCallback(() => {
    if (supported) {
      window.speechSynthesis.cancel();
    }
    setSpeaking(false);
    setPaused(false);
    setActiveLang(null);
  }, [supported]);

  useEffect(() => {
    return () => {
      if (supported) {
        window.speechSynthesis.cancel();
      }
    };
  }, [supported]);

  const speak = useCallback(
    (text: string, lang: LanguageCode) => {
      setNotice(null);
      if (!supported) {
        setNotice('Text-to-speech is not supported in this browser.');
        return;
      }
      const cleaned = text.trim();
      if (!cleaned) {
        setNotice('Run an analysis first to listen to the advisory.');
        return;
      }

      // Cancel any ongoing session to prevent overlapping audio.
      window.speechSynthesis.cancel();

      const targetTag = LANG_TO_BCP47[lang];
      const prefix = LANG_PREFIX[lang];
      const voices = window.speechSynthesis.getVoices();
      const exactVoice = voices.find((v) => v.lang.toLowerCase() === targetTag.toLowerCase());
      const prefixVoice =
        exactVoice || voices.find((v) => v.lang.toLowerCase().startsWith(prefix));

      // Do not silently speak Hindi or Telugu text using an incompatible English voice.
      if (lang !== 'en' && voices.length > 0 && !prefixVoice) {
        const langName = lang === 'te' ? 'Telugu (te-IN)' : 'Hindi (hi-IN)';
        setNotice(
          `No ${langName} voice is installed in this browser/OS. Playback stopped rather than reading in the wrong language.`,
        );
        return;
      }

      const utterance = new SpeechSynthesisUtterance(cleaned);
      utterance.lang = prefixVoice ? prefixVoice.lang : targetTag;
      if (prefixVoice) {
        utterance.voice = prefixVoice;
      } else if (voices.length === 0) {
        setNotice(
          `Browser voices are still loading or unavailable for ${targetTag}. Check OS speech settings if you hear no audio.`,
        );
      }
      utterance.rate = 0.96;

      utterance.onstart = () => {
        setSpeaking(true);
        setPaused(false);
        setActiveLang(lang);
      };
      utterance.onend = () => {
        setSpeaking(false);
        setPaused(false);
        setActiveLang(null);
      };
      utterance.onerror = () => {
        setSpeaking(false);
        setPaused(false);
        setActiveLang(null);
        setNotice('Audio playback could not start in this browser.');
      };

      window.speechSynthesis.speak(utterance);
      setSpeaking(true);
      setPaused(false);
      setActiveLang(lang);
    },
    [supported],
  );

  const togglePause = useCallback(() => {
    if (!supported || !speaking) return;
    if (paused) {
      window.speechSynthesis.resume();
      setPaused(false);
    } else {
      window.speechSynthesis.pause();
      setPaused(true);
    }
  }, [paused, speaking, supported]);

  return { supported, speaking, paused, notice, activeLang, speak, togglePause, stop };
}

interface SpeechRecognitionLike {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onresult: ((ev: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: ((ev: { error: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}

type SpeechRecognitionCtor = new () => SpeechRecognitionLike;

function getRecognitionCtor(): SpeechRecognitionCtor | null {
  if (typeof window === 'undefined') return null;
  const win = window as unknown as {
    SpeechRecognition?: SpeechRecognitionCtor;
    webkitSpeechRecognition?: SpeechRecognitionCtor;
  };
  return win.SpeechRecognition || win.webkitSpeechRecognition || null;
}

export function useSpeechInput(onTranscript: (text: string) => void) {
  const ctor = getRecognitionCtor();
  const supported = ctor !== null;
  const recognitionRef = useRef<SpeechRecognitionLike | null>(null);
  const [listening, setListening] = useState(false);
  const [micNotice, setMicNotice] = useState<string | null>(null);

  const stopListening = useCallback(() => {
    recognitionRef.current?.stop();
    setListening(false);
  }, []);

  useEffect(() => {
    return () => {
      recognitionRef.current?.stop();
    };
  }, []);

  const startListening = useCallback(
    (lang: LanguageCode) => {
      setMicNotice(null);
      const Ctor = getRecognitionCtor();
      if (!Ctor) {
        setMicNotice('Voice input is not supported in this browser. Please type your question.');
        return;
      }
      try {
        recognitionRef.current?.stop();
        const rec = new Ctor();
        rec.lang = LANG_TO_BCP47[lang];
        rec.continuous = false;
        rec.interimResults = false;
        rec.onresult = (ev) => {
          const spoken = ev.results?.[0]?.[0]?.transcript || '';
          if (spoken.trim()) {
            onTranscript(spoken.trim());
            setMicNotice(`Recognized: "${spoken.trim()}"`);
          }
        };
        rec.onerror = (ev) => {
          setListening(false);
          if (ev.error === 'not-allowed' || ev.error === 'service-not-allowed') {
            setMicNotice('Microphone permission was denied. Allow mic access or type your question.');
          } else {
            setMicNotice('Could not hear speech clearly. Please try again or type your question.');
          }
        };
        rec.onend = () => {
          setListening(false);
        };
        recognitionRef.current = rec;
        rec.start();
        setListening(true);
      } catch {
        setListening(false);
        setMicNotice('Unable to start microphone input in this browser.');
      }
    },
    [onTranscript],
  );

  return { supported, listening, micNotice, startListening, stopListening };
}
