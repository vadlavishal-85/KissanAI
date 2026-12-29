import { Globe } from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import type { LanguageCode } from '../types/api';

interface LanguageSelectorProps {
  id?: string;
}

export function LanguageSelector({ id = 'language-select' }: LanguageSelectorProps) {
  const { language, setLanguage, t } = useLanguage();

  return (
    <div className="lang-select-wrap">
      <Globe size={15} aria-hidden="true" />
      <label htmlFor={id} className="sr-only" style={{ position: 'absolute', width: 1, height: 1, overflow: 'hidden', clip: 'rect(0,0,0,0)' }}>
        {t.languageLabel}
      </label>
      <select
        id={id}
        className="lang-select"
        aria-label={t.languageLabel}
        value={language}
        onChange={(e) => setLanguage(e.target.value as LanguageCode)}
      >
        <option value="en">English</option>
        <option value="hi">हिंदी (Hindi)</option>
        <option value="te">తెలుగు (Telugu)</option>
      </select>
    </div>
  );
}
