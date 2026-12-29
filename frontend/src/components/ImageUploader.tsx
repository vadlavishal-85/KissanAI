import { useEffect, useRef, useState, type DragEvent } from 'react';
import { RefreshCw, Trash2, UploadCloud } from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';

const ALLOWED_EXTENSIONS = new Set(['.jpg', '.jpeg', '.png', '.webp', '.bmp']);
const ALLOWED_MIME = new Set([
  'image/jpeg',
  'image/jpg',
  'image/png',
  'image/webp',
  'image/bmp',
]);
const MAX_BYTES = 10 * 1024 * 1024;

interface ImageUploaderProps {
  file: File | null;
  onFileChange: (file: File | null) => void;
  disabled?: boolean;
  inputId?: string;
}

export function ImageUploader({
  file,
  onFileChange,
  disabled = false,
  inputId = 'leaf-image-input',
}: ImageUploaderProps) {
  const { t } = useLanguage();
  const inputRef = useRef<HTMLInputElement>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [validationError, setValidationError] = useState<string | null>(null);

  useEffect(() => {
    if (!file) {
      setPreviewUrl(null);
      return;
    }
    const url = URL.createObjectURL(file);
    setPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  const validateAndSelect = (selected: File | null) => {
    setValidationError(null);
    if (!selected) {
      onFileChange(null);
      return;
    }
    const extIdx = selected.name.lastIndexOf('.');
    const ext = extIdx >= 0 ? selected.name.slice(extIdx).toLowerCase() : '';
    const mimeOk = !selected.type || ALLOWED_MIME.has(selected.type.toLowerCase());
    const extOk = !ext || ALLOWED_EXTENSIONS.has(ext);
    if (!mimeOk || !extOk || (!selected.type && !ext)) {
      setValidationError(t.uploadInvalidType);
      return;
    }
    if (selected.size > MAX_BYTES) {
      setValidationError(t.uploadTooLarge);
      return;
    }
    onFileChange(selected);
  };

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setIsDragging(false);
    if (disabled) return;
    const dropped = e.dataTransfer.files?.[0] || null;
    validateAndSelect(dropped);
  };

  const openFilePicker = () => {
    if (!disabled) {
      inputRef.current?.click();
    }
  };

  return (
    <div>
      <input
        ref={inputRef}
        id={inputId}
        type="file"
        accept=".jpg,.jpeg,.png,.webp,.bmp,image/jpeg,image/png,image/webp,image/bmp"
        style={{ display: 'none' }}
        onChange={(e) => {
          validateAndSelect(e.target.files?.[0] || null);
          e.target.value = '';
        }}
        disabled={disabled}
      />

      {!file || !previewUrl ? (
        <div
          className={`dropzone ${isDragging ? 'dragging' : ''}`}
          role="button"
          tabIndex={disabled ? -1 : 0}
          aria-label={t.uploadDropPrompt}
          onClick={openFilePicker}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ' ') {
              e.preventDefault();
              openFilePicker();
            }
          }}
          onDragOver={(e) => {
            e.preventDefault();
            if (!disabled) setIsDragging(true);
          }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={handleDrop}
        >
          <div className="dropzone-icon" aria-hidden="true">
            <UploadCloud size={22} />
          </div>
          <p className="dropzone-text">{t.uploadDropPrompt}</p>
          <button
            type="button"
            className="btn btn-secondary"
            disabled={disabled}
            onClick={(e) => {
              e.stopPropagation();
              openFilePicker();
            }}
          >
            {t.uploadBrowseBtn}
          </button>
        </div>
      ) : (
        <div className="preview-box">
          <img src={previewUrl} alt="Selected tomato leaf preview" className="preview-img" />
          <div className="preview-meta">
            <span className="preview-name" title={file.name}>
              {file.name}
            </span>
            <div className="preview-actions">
              <button
                type="button"
                className="btn btn-secondary"
                style={{ padding: '0.45rem 0.8rem', fontSize: '0.84rem' }}
                onClick={openFilePicker}
                disabled={disabled}
              >
                <RefreshCw size={14} aria-hidden="true" />
                {t.uploadChangeBtn}
              </button>
              <button
                type="button"
                className="btn btn-ghost-danger"
                onClick={() => {
                  setValidationError(null);
                  onFileChange(null);
                }}
                disabled={disabled}
              >
                <Trash2 size={14} aria-hidden="true" />
                {t.uploadRemoveBtn}
              </button>
            </div>
          </div>
        </div>
      )}

      {validationError && (
        <div className="notice notice-danger" role="alert" style={{ marginTop: '0.75rem' }}>
          <span>{validationError}</span>
        </div>
      )}
    </div>
  );
}
