import { ExternalLink, FileText } from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import type { AdvisoryCitation, RetrievedEvidence } from '../types/api';

interface EvidenceCitationsProps {
  citations?: AdvisoryCitation[];
  evidence?: RetrievedEvidence[];
}

export function EvidenceCitations({ citations = [], evidence = [] }: EvidenceCitationsProps) {
  const { t } = useLanguage();
  const hasItems = evidence.length > 0 || citations.length > 0;

  return (
    <section className="card" aria-labelledby="evidence-heading">
      <h2 id="evidence-heading" className="card-title" style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
        <FileText size={19} aria-hidden="true" />
        {t.evidenceHeading}
      </h2>

      {!hasItems ? (
        <p style={{ margin: '0.6rem 0 0', fontSize: '0.9rem', color: 'var(--text-muted)' }}>
          {t.evidenceEmpty}
        </p>
      ) : (
        <div>
          {evidence.length > 0
            ? evidence.map((item) => (
                <article key={item.chunk_id} className="evidence-item">
                  <div className="evidence-title">
                    {item.source_title || item.source_id}
                  </div>
                  <div className="evidence-meta">
                    {t.evidenceSourceLabel}: {item.publisher || item.source_id} ·{' '}
                    {t.evidenceCitationLabel}: <code>{item.source_id}</code> ({item.section_or_page})
                  </div>
                  <p className="evidence-text">{item.text}</p>
                  {item.source_url && (
                    <a
                      href={item.source_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      style={{ fontSize: '0.84rem', display: 'inline-flex', alignItems: 'center', gap: '0.3rem', fontWeight: 500 }}
                    >
                      {t.evidenceOpenSource}
                      <ExternalLink size={13} aria-hidden="true" />
                    </a>
                  )}
                </article>
              ))
            : citations.map((c) => (
                <article key={c.chunk_id} className="evidence-item">
                  <div className="evidence-title">{c.source_title || c.source_id}</div>
                  <div className="evidence-meta">
                    {t.evidenceCitationLabel}: <code>{c.source_id}</code> ({c.section_or_page})
                  </div>
                  {c.source_url && (
                    <a
                      href={c.source_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      style={{ fontSize: '0.84rem', display: 'inline-flex', alignItems: 'center', gap: '0.3rem', fontWeight: 500 }}
                    >
                      {t.evidenceOpenSource}
                      <ExternalLink size={13} aria-hidden="true" />
                    </a>
                  )}
                </article>
              ))}
        </div>
      )}
    </section>
  );
}
