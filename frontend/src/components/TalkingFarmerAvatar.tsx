import { Mic } from 'lucide-react';
import farmerAvatar from '../assets/farmer-assistant-avatar.jpg';
import { ACTIVE_AVATAR_PROVIDER } from '../services/avatarProvider';

interface TalkingFarmerAvatarProps {
  speaking: boolean;
  label: string;
  speakingText: string;
  lipSyncNotice: string;
}

export function TalkingFarmerAvatar({
  speaking,
  label,
  speakingText,
  lipSyncNotice,
}: TalkingFarmerAvatarProps) {
  return (
    <div className="ask-avatar-sticky">
      <div
        className={`ask-avatar-card ${speaking ? 'speaking' : ''}`}
        data-speaking={speaking ? 'true' : 'false'}
        data-avatar-mode={ACTIVE_AVATAR_PROVIDER.mode}
        aria-label={speaking ? speakingText : label}
      >
        <img
          src={farmerAvatar}
          alt="Friendly Indian tomato farmer assistant wearing a white turban"
          className="ask-avatar-photo"
        />

        {/* Animated green sound wave arcs appear strictly while speech plays */}
        <div className="ask-avatar-waves" aria-hidden="true">
          <span className="ask-wave-arc w1" />
          <span className="ask-wave-arc w2" />
          <span className="ask-wave-arc w3" />
        </div>

        <div className="ask-avatar-status-bar">
          <div className="ask-avatar-pill">
            {speaking ? (
              <span className="ask-avatar-live-dot" aria-hidden="true" />
            ) : (
              <Mic size={15} aria-hidden="true" />
            )}
            <span>{speaking ? speakingText : label}</span>
          </div>
        </div>
      </div>
      <div className="ask-avatar-caption">{lipSyncNotice}</div>
    </div>
  );
}
