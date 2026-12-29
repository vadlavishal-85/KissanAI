import { useCallback, useEffect, useRef, useState } from 'react';
import { transcribeAudioWithSarvam } from '../services/voiceClient';
import type { LanguageCode } from '../types/api';

const REC_MESSAGES: Record<
  LanguageCode,
  {
    unsupported: string;
    permDenied: string;
    noMic: string;
    noSpeech: string;
    networkErr: string;
    tooShort: string;
  }
> = {
  en: {
    unsupported: 'Audio recording is not supported in this browser. Please type your question or use Chrome/Edge.',
    permDenied: 'Microphone permission was denied. Please allow microphone access in your browser settings and try again.',
    noMic: 'No microphone was detected on this device. Please connect a microphone or type your question.',
    noSpeech: 'No clear speech was detected. Please speak clearly closer to the microphone and retry.',
    networkErr: 'Could not reach KisanAI speech recognition service. Please check the backend and retry.',
    tooShort: 'Recording was too short. Please tap the microphone, speak your question, then tap to stop.',
  },
  hi: {
    unsupported: 'इस ब्राउज़र में ऑडियो रिकॉर्डिंग समर्थित नहीं है। कृपया प्रश्न लिखें या Chrome/Edge का उपयोग करें।',
    permDenied: 'माइक्रोफ़ोन की अनुमति अस्वीकार की गई। कृपया ब्राउज़र सेटिंग्स में माइक्रोफ़ोन की अनुमति दें।',
    noMic: 'इस डिवाइस पर कोई माइक्रोफ़ोन नहीं मिला। कृपया माइक्रोफ़ोन जोड़ें या अपना प्रश्न लिखें।',
    noSpeech: 'कोई स्पष्ट आवाज़ नहीं सुनाई दी। कृपया माइक के पास स्पष्ट बोलकर पुनः प्रयास करें।',
    networkErr: 'KisanAI वाक्-पहचान सेवा से संपर्क नहीं हो सका। कृपया बैकएंड जांचकर पुनः प्रयास करें।',
    tooShort: 'रिकॉर्डिंग बहुत छोटी थी। कृपया माइक दबाएं, अपना प्रश्न बोलें, फिर रोकने के लिए दबाएं।',
  },
  te: {
    unsupported: 'ఈ బ్రౌజర్‌లో ఆడియో రికార్డింగ్ అందుబాటులో లేదు. దయచేసి ప్రశ్నను టైప్ చేయండి లేదా Chrome/Edge వాడండి.',
    permDenied: 'మైక్రోఫోన్ అనుమతి నిరాకరించబడింది. దయచేసి బ్రౌజర్ సెట్టింగులలో మైక్రోఫోన్ అనుమతి ఇవ్వండి.',
    noMic: 'ఈ పరికరంలో మైక్రోఫోన్ కనుగొనబడలేదు. దయచేసి మైక్రోఫోన్ కనెక్ట్ చేయండి లేదా ప్రశ్నను టైప్ చేయండి.',
    noSpeech: 'స్పష్టమైన మాట వినిపించలేదు. దయచేసి మైక్రోఫోన్ దగ్గరగా స్పష్టంగా మాట్లాడి మళ్ళీ ప్రయత్నించండి.',
    networkErr: 'KisanAI స్పీచ్ రికగ్నిషన్ సేవతో కనెక్ట్ కాలేకపోయాము. దయచేసి బ్యాకెండ్ తనిఖీ చేసి మళ్ళీ ప్రయత్నించండి.',
    tooShort: 'రికార్డింగ్ చాలా చిన్నగా ఉంది. మైక్ నొక్కి మీ ప్రశ్న మాట్లాడిన తర్వాత ఆపడానికి నొక్కండి.',
  },
};

function pickAudioMime(): { mimeType: string; ext: string } {
  if (typeof MediaRecorder === 'undefined') return { mimeType: '', ext: 'webm' };
  const candidates = [
    { mimeType: 'audio/webm;codecs=opus', ext: 'webm' },
    { mimeType: 'audio/webm', ext: 'webm' },
    { mimeType: 'audio/ogg;codecs=opus', ext: 'ogg' },
    { mimeType: 'audio/mp4', ext: 'm4a' },
  ];
  for (const c of candidates) {
    if (MediaRecorder.isTypeSupported(c.mimeType)) return c;
  }
  return { mimeType: '', ext: 'webm' };
}

export interface SarvamVoiceRecorderState {
  supported: boolean;
  recording: boolean;
  transcribing: boolean;
  errorMsg: string | null;
  recordingSeconds: number;
  startRecording: (lang: LanguageCode) => Promise<void>;
  stopRecording: () => void;
  clearError: () => void;
}

export function useSarvamVoiceRecorder(
  onTranscript: (text: string, lang: LanguageCode) => void,
): SarvamVoiceRecorderState {
  const supported =
    typeof window !== 'undefined' &&
    typeof navigator !== 'undefined' &&
    Boolean(navigator.mediaDevices?.getUserMedia) &&
    typeof MediaRecorder !== 'undefined';

  const [recording, setRecording] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [recordingSeconds, setRecordingSeconds] = useState(0);

  const recorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<BlobPart[]>([]);
  const timerRef = useRef<number | null>(null);
  const activeLangRef = useRef<LanguageCode>('en');
  const onTranscriptRef = useRef(onTranscript);
  onTranscriptRef.current = onTranscript;

  const cleanupStream = useCallback(() => {
    if (timerRef.current !== null) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    recorderRef.current = null;
  }, []);

  useEffect(() => {
    return () => {
      try {
        if (recorderRef.current && recorderRef.current.state !== 'inactive') {
          recorderRef.current.stop();
        }
      } catch {
        // Ignore teardown errors
      }
      cleanupStream();
    };
  }, [cleanupStream]);

  const stopRecording = useCallback(() => {
    const rec = recorderRef.current;
    if (rec && rec.state !== 'inactive') {
      rec.stop();
    }
    setRecording(false);
  }, []);

  const startRecording = useCallback(
    async (lang: LanguageCode) => {
      setErrorMsg(null);
      activeLangRef.current = lang;
      const msgs = REC_MESSAGES[lang];

      if (!supported) {
        setErrorMsg(msgs.unsupported);
        return;
      }

      let stream: MediaStream;
      try {
        stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      } catch (err) {
        const name = err instanceof DOMException ? err.name : '';
        if (name === 'NotAllowedError' || name === 'PermissionDeniedError') {
          setErrorMsg(msgs.permDenied);
        } else if (name === 'NotFoundError' || name === 'DevicesNotFoundError') {
          setErrorMsg(msgs.noMic);
        } else {
          setErrorMsg(msgs.permDenied);
        }
        return;
      }

      streamRef.current = stream;
      chunksRef.current = [];
      const { mimeType, ext } = pickAudioMime();

      let rec: MediaRecorder;
      try {
        rec = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);
      } catch {
        cleanupStream();
        setErrorMsg(msgs.unsupported);
        return;
      }

      rec.ondataavailable = (ev) => {
        if (ev.data && ev.data.size > 0) chunksRef.current.push(ev.data);
      };

      rec.onstop = () => {
        const recordedLang = activeLangRef.current;
        const langMsgs = REC_MESSAGES[recordedLang];
        const blob = new Blob(chunksRef.current, { type: mimeType || 'audio/webm' });
        cleanupStream();
        setRecording(false);

        if (blob.size < 400) {
          setErrorMsg(langMsgs.tooShort);
          return;
        }

        setTranscribing(true);
        void transcribeAudioWithSarvam(blob, recordedLang, `question.${ext}`)
          .then((res) => {
            if (res.status === 'ok' && res.transcript && res.transcript.trim()) {
              onTranscriptRef.current(res.transcript.trim(), recordedLang);
            } else if (res.status === 'no_speech') {
              setErrorMsg(langMsgs.noSpeech);
            } else {
              setErrorMsg(res.message || langMsgs.networkErr);
            }
          })
          .catch(() => {
            setErrorMsg(langMsgs.networkErr);
          })
          .finally(() => {
            setTranscribing(false);
          });
      };

      recorderRef.current = rec;
      rec.start();
      setRecording(true);
      setRecordingSeconds(0);
      timerRef.current = window.setInterval(() => {
        setRecordingSeconds((prev) => {
          if (prev >= 29) {
            // Sarvam REST STT supports up to 30 seconds per clip.
            if (recorderRef.current && recorderRef.current.state !== 'inactive') {
              recorderRef.current.stop();
            }
            return 30;
          }
          return prev + 1;
        });
      }, 1000);
    },
    [supported, cleanupStream],
  );

  const clearError = useCallback(() => setErrorMsg(null), []);

  return {
    supported,
    recording,
    transcribing,
    errorMsg,
    recordingSeconds,
    startRecording,
    stopRecording,
    clearError,
  };
}
