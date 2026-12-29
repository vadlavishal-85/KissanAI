import { useState } from 'react';
import { History, MessageSquarePlus, Search, Trash2 } from 'lucide-react';
import type { ConversationSummary } from '../services/conversationClient';
import type { LanguageCode } from '../types/api';

const HIST_COPY: Record<
  LanguageCode,
  {
    title: string;
    newChat: string;
    searchPlaceholder: string;
    empty: string;
    clearAll: string;
    confirmClear: string;
    cancel: string;
    deleteChat: string;
    guestNote: string;
    msgs: string;
  }
> = {
  en: {
    title: 'Chat History',
    newChat: 'New Chat',
    searchPlaceholder: 'Search chats…',
    empty: 'No saved conversations yet.',
    clearAll: 'Clear All',
    confirmClear: 'Confirm Clear',
    cancel: 'Cancel',
    deleteChat: 'Delete conversation',
    guestNote: 'Saved locally per browser guest session',
    msgs: 'msgs',
  },
  hi: {
    title: 'बातचीत इतिहास',
    newChat: 'नई चैट',
    searchPlaceholder: 'बातचीत खोजें…',
    empty: 'अभी कोई सहेजी गई बातचीत नहीं है।',
    clearAll: 'सभी हटाएं',
    confirmClear: 'हटाने की पुष्टि करें',
    cancel: 'रद्द करें',
    deleteChat: 'बातचीत हटाएं',
    guestNote: 'यह सत्र इस ब्राउज़र में सुरक्षित सहेजा गया है',
    msgs: 'संदेश',
  },
  te: {
    title: 'చాట్ చరిత్ర',
    newChat: 'కొత్త చాట్',
    searchPlaceholder: 'చాట్‌లను వెతకండి…',
    empty: 'ఇంకా సేవ్ చేసిన సంభాషణలు లేవు.',
    clearAll: 'అన్నీ తొలగించు',
    confirmClear: 'తొలగింపును నిర్ధారించండి',
    cancel: 'రద్దు చేయండి',
    deleteChat: 'సంభాషణను తొలగించు',
    guestNote: 'ఈ బ్రౌజర్ అతిథి సెషన్‌లో సేవ్ చేయబడుతుంది',
    msgs: 'సందేశాలు',
  },
};

function formatTime(iso: string | null): string {
  if (!iso) return '';
  try {
    const dt = new Date(iso);
    if (Number.isNaN(dt.getTime())) return '';
    return dt.toLocaleString(undefined, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
  } catch {
    return '';
  }
}

interface ConversationHistoryPanelProps {
  language: LanguageCode;
  conversations: ConversationSummary[];
  activeConversationId: string | null;
  searchQuery: string;
  loading: boolean;
  onSearchChange: (q: string) => void;
  onNewChat: () => void;
  onSelect: (id: string) => void;
  onDelete: (id: string) => void;
  onClearAll: () => void;
}

export function ConversationHistoryPanel({
  language,
  conversations,
  activeConversationId,
  searchQuery,
  loading,
  onSearchChange,
  onNewChat,
  onSelect,
  onDelete,
  onClearAll,
}: ConversationHistoryPanelProps) {
  const copy = HIST_COPY[language];
  const [confirmingClear, setConfirmingClear] = useState(false);
  const safeList = Array.isArray(conversations) ? conversations : [];

  return (
    <aside className="ask-history-card" aria-label={copy.title}>
      <div className="ask-history-head">
        <div className="ask-history-title">
          <History size={16} aria-hidden="true" />
          <span>{copy.title}</span>
        </div>
        <button type="button" className="ask-new-chat-btn" onClick={onNewChat}>
          <MessageSquarePlus size={14} aria-hidden="true" />
          <span>{copy.newChat}</span>
        </button>
      </div>

      <div className="ask-history-search">
        <Search size={14} aria-hidden="true" />
        <input
          type="search"
          aria-label={copy.searchPlaceholder}
          placeholder={copy.searchPlaceholder}
          value={searchQuery}
          onChange={(e) => onSearchChange(e.target.value)}
        />
      </div>

      <div className="ask-history-list">
        {loading && safeList.length === 0 ? (
          <p className="ask-history-empty">…</p>
        ) : safeList.length === 0 ? (
          <p className="ask-history-empty">{copy.empty}</p>
        ) : (
          safeList.map((c) => {
            const isActive = c.conversation_id === activeConversationId;
            return (
              <div
                key={c.conversation_id}
                className={`ask-history-item ${isActive ? 'active' : ''}`}
              >
                <button
                  type="button"
                  className="ask-history-item-btn"
                  aria-current={isActive ? 'true' : undefined}
                  onClick={() => onSelect(c.conversation_id)}
                >
                  <span className="ask-history-item-title">{c.conversation_title}</span>
                  <span className="ask-history-item-meta">
                    <span className="ask-history-lang">{c.selected_language.toUpperCase()}</span>
                    <span>
                      {c.message_count} {copy.msgs}
                    </span>
                    {c.last_message_at && <span>· {formatTime(c.last_message_at)}</span>}
                  </span>
                </button>
                <button
                  type="button"
                  className="ask-history-del-btn"
                  aria-label={`${copy.deleteChat}: ${c.conversation_title}`}
                  title={copy.deleteChat}
                  onClick={() => onDelete(c.conversation_id)}
                >
                  <Trash2 size={14} aria-hidden="true" />
                </button>
              </div>
            );
          })
        )}
      </div>

      <div className="ask-history-foot">
        <span className="ask-history-guest">{copy.guestNote}</span>
        {safeList.length > 0 && !confirmingClear && (
          <button
            type="button"
            className="ask-history-clear-btn"
            onClick={() => setConfirmingClear(true)}
          >
            <Trash2 size={12} aria-hidden="true" />
            <span>{copy.clearAll}</span>
          </button>
        )}
        {confirmingClear && (
          <div className="ask-history-confirm">
            <button
              type="button"
              className="ask-confirm-danger"
              onClick={() => {
                setConfirmingClear(false);
                onClearAll();
              }}
            >
              {copy.confirmClear}
            </button>
            <button
              type="button"
              className="ask-confirm-cancel"
              onClick={() => setConfirmingClear(false)}
            >
              {copy.cancel}
            </button>
          </div>
        )}
      </div>
    </aside>
  );
}
