export function DetectTomatoIcon() {
  return (
    <svg className="detect-tomato-icon" viewBox="0 0 84 88" fill="none" aria-hidden="true">
      <defs>
        <radialGradient id="det-tom-grad" cx="38%" cy="35%" r="65%">
          <stop offset="0%" stopColor="#ff6242" />
          <stop offset="38%" stopColor="#ea2211" />
          <stop offset="82%" stopColor="#bc0d06" />
          <stop offset="100%" stopColor="#850502" />
        </radialGradient>
      </defs>
      <path d="M41 34C30 30 14 25 7 12C20 11 34 17 42 29Z" fill="#2c8f1d" />
      <path d="M43 33C54 28 70 21 77 9C64 9 50 15 42 28Z" fill="#3a9f27" />
      <path d="M41 31C40 23 42 15 47 10" stroke="#1e6512" strokeWidth="3.6" strokeLinecap="round" />
      <ellipse cx="42" cy="56" rx="29" ry="26" fill="url(#det-tom-grad)" />
      <ellipse cx="29" cy="48" rx="7.5" ry="10" transform="rotate(-24 29 48)" fill="#fff" opacity="0.45" />
      <path
        d="M42 34C38 39 32 42 26 40C31 37 35 34 39 32C36 30 33 28 30 26C36 27 40 29 43 32C47 28 53 26 58 25C54 29 50 32 46 34C52 36 56 39 59 43C53 42 46 39 42 34Z"
        fill="#247d17"
      />
    </svg>
  );
}

export function VoiceBotAvatar({ size = 28 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 48 48" fill="none" aria-hidden="true">
      <circle cx="24" cy="24" r="22" fill="#e7f6e5" />
      <path d="M24 12C24 8 28 5 33 6C31 11 27 13 24 12Z" fill="#2c941e" />
      <rect x="11" y="14" width="26" height="21" rx="10" fill="#ffffff" stroke="#1d7416" strokeWidth="2.4" />
      <rect x="15.5" y="18.5" width="17" height="12" rx="6" fill="#0f3c18" />
      <circle cx="20.5" cy="24.5" r="2.2" fill="#a8f59d" />
      <circle cx="27.5" cy="24.5" r="2.2" fill="#a8f59d" />
      <path d="M21 28.2C22.4 29.4 25.6 29.4 27 28.2" stroke="#a8f59d" strokeWidth="1.6" strokeLinecap="round" />
    </svg>
  );
}

export function WaveformBars({ active = false }: { active?: boolean }) {
  const heights = [6, 12, 18, 9, 20, 14, 7, 17, 11, 15, 8, 13, 6];
  return (
    <span className="detect-waveform" aria-hidden="true">
      {heights.map((h, i) => (
        <span
          key={i}
          className="detect-wave-bar"
          style={{
            height: `${h}px`,
            opacity: active ? 1 : 0.65,
            backgroundColor: active ? '#0d6f12' : '#359437',
          }}
        />
      ))}
    </span>
  );
}

export function CausesIllustration() {
  return (
    <svg width="100%" height="58" viewBox="0 0 110 62" fill="none" aria-hidden="true">
      <rect width="110" height="62" rx="8" fill="#fdf1ed" />
      <circle cx="38" cy="25" r="10" fill="#d94e34" opacity="0.88" />
      <circle cx="38" cy="25" r="5" fill="#f7a08d" />
      <circle cx="70" cy="23" r="8" fill="#c93b25" opacity="0.82" />
      <circle cx="56" cy="43" r="9" fill="#e06246" opacity="0.85" />
      <path d="M38 11V14M38 36V39M24 25H27M49 25H52M70 11V14M70 32V35M59 23H62M78 23H81" stroke="#b02c18" strokeWidth="2" strokeLinecap="round" />
    </svg>
  );
}

export function SpreadIllustration() {
  return (
    <svg width="100%" height="58" viewBox="0 0 110 62" fill="none" aria-hidden="true">
      <rect width="110" height="62" rx="8" fill="#edf7ed" />
      <path d="M18 22H62C68 22 68 14 62 14" stroke="#2d8d2b" strokeWidth="2.4" strokeLinecap="round" />
      <path d="M14 31H78C85 31 85 39 78 39" stroke="#3ea03c" strokeWidth="2.4" strokeLinecap="round" />
      <ellipse cx="44" cy="44" rx="8" ry="4.5" transform="rotate(-20 44 44)" fill="#58b847" />
      <ellipse cx="74" cy="20" rx="7.5" ry="4" transform="rotate(18 74 20)" fill="#3b9e2e" />
      <ellipse cx="66" cy="47" rx="6.5" ry="3.6" transform="rotate(-10 66 47)" fill="#7ed163" />
    </svg>
  );
}

export function ManagementIllustration() {
  return (
    <svg width="100%" height="58" viewBox="0 0 110 62" fill="none" aria-hidden="true">
      <rect width="110" height="62" rx="8" fill="#eef8ee" />
      <path d="M16 52C36 45 74 45 94 52V58H16V52Z" fill="#6b5134" opacity="0.7" />
      <path d="M46 49V26" stroke="#1f7b19" strokeWidth="3.2" strokeLinecap="round" />
      <path d="M46 34C34 31 28 24 27 16C36 17 44 23 46 34Z" fill="#46a938" />
      <path d="M46 30C57 25 63 18 65 10C55 12 48 19 46 30Z" fill="#2e8e22" />
      <path d="M77 21L89 26V36C89 43 83 48 77 50C71 48 65 43 65 36V26L77 21Z" fill="#177a14" />
      <path d="M72.5 35.5L75.8 38.8L82 32" stroke="#ffffff" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function EvidenceIllustration() {
  return (
    <svg width="100%" height="58" viewBox="0 0 110 62" fill="none" aria-hidden="true">
      <rect width="110" height="62" rx="8" fill="#edf6fb" />
      <rect x="26" y="38" width="58" height="12" rx="3" fill="#2d7a4a" />
      <rect x="22" y="25" width="62" height="12" rx="3" fill="#e59e2d" />
      <rect x="29" y="12" width="54" height="12" rx="3" fill="#2b75a8" />
      <rect x="33" y="15" width="44" height="6" rx="1.5" fill="#e6f2fa" />
      <rect x="28" y="28" width="48" height="6" rx="1.5" fill="#fff3dc" />
      <rect x="32" y="41" width="44" height="6" rx="1.5" fill="#e4f5ea" />
    </svg>
  );
}

export function TomatoBranchIllustration() {
  return (
    <svg width="190" height="156" viewBox="0 0 210 172" fill="none" aria-hidden="true">
      <defs>
        <radialGradient id="br-tom-1" cx="36%" cy="34%" r="66%">
          <stop offset="0%" stopColor="#ff6c49" />
          <stop offset="45%" stopColor="#e52412" />
          <stop offset="100%" stopColor="#9f0c05" />
        </radialGradient>
        <radialGradient id="br-tom-2" cx="36%" cy="34%" r="66%">
          <stop offset="0%" stopColor="#ff7452" />
          <stop offset="48%" stopColor="#ec2714" />
          <stop offset="100%" stopColor="#a70d06" />
        </radialGradient>
        <linearGradient id="br-leaf" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#65be3d" />
          <stop offset="100%" stopColor="#27791b" />
        </linearGradient>
      </defs>
      <circle cx="108" cy="86" r="76" fill="#eaf7e7" />
      {/* Branch stems */}
      <path d="M26 78 C68 68, 118 66, 160 88" stroke="#2f7d1d" strokeWidth="5" strokeLinecap="round" />
      <path d="M88 70 C82 52, 74 38, 66 26" stroke="#2f7d1d" strokeWidth="3.5" strokeLinecap="round" />
      <path d="M120 71 C132 54, 146 40, 156 28" stroke="#2f7d1d" strokeWidth="3.5" strokeLinecap="round" />
      <path d="M92 72 C74 88, 56 102, 42 118" stroke="#2f7d1d" strokeWidth="3.5" strokeLinecap="round" />
      {/* Serrated tomato leaves */}
      <path d="M22 76 C28 54, 48 44, 66 56 C52 72, 36 80, 22 76 Z" fill="url(#br-leaf)" />
      <path d="M64 24 C82 26, 94 42, 86 60 C70 52, 60 38, 64 24 Z" fill="#46a32e" />
      <path d="M104 20 C122 26, 132 42, 120 62 C104 50, 96 36, 104 20 Z" fill="url(#br-leaf)" />
      <path d="M158 26 C164 46, 154 64, 134 68 C134 48, 144 34, 158 26 Z" fill="#52b137" />
      <path d="M40 120 C44 98, 62 86, 82 94 C72 114, 56 126, 40 120 Z" fill="url(#br-leaf)" />
      <path d="M88 80 C106 84, 114 98, 108 118 C90 110, 82 96, 88 80 Z" fill="#3a9225" />
      <path d="M168 68 C184 74, 190 92, 178 108 C164 98, 160 84, 168 68 Z" fill="#4aa631" />
      {/* Subtle veins */}
      <path d="M28 73 L58 59 M68 30 L82 54 M107 26 L118 56 M46 115 L76 96" stroke="#b5ef93" strokeWidth="1.2" opacity="0.55" strokeLinecap="round" />
      {/* Two ripe red tomatoes */}
      <ellipse cx="122" cy="119" rx="22" ry="20" fill="url(#br-tom-1)" />
      <ellipse cx="114" cy="112" rx="5.5" ry="7.5" transform="rotate(-22 114 112)" fill="#fff" opacity="0.45" />
      <path d="M122 101 C118 106, 113 108, 108 107 C113 103, 118 100, 122 100 C126 98, 131 99, 135 102 C130 103, 126 105, 122 101 Z" fill="#237a17" />
      <ellipse cx="147" cy="112" rx="21" ry="19" fill="url(#br-tom-2)" />
      <ellipse cx="139" cy="105" rx="5" ry="7" transform="rotate(-20 139 105)" fill="#fff" opacity="0.45" />
      <path d="M147 95 C143 100, 138 101, 134 100 C138 97, 143 94, 147 94 C151 92, 156 93, 160 96 C155 97, 151 99, 147 95 Z" fill="#237a17" />
    </svg>
  );
}

export function ExampleLeafIllustration({
  variant,
}: {
  variant: 'healthy' | 'early_blight' | 'bacterial_spot' | 'mosaic_virus';
}) {
  return (
    <svg width="100%" height="58" viewBox="0 0 112 62" fill="none" aria-hidden="true">
      <rect width="112" height="62" rx="8" fill={variant === 'healthy' ? '#dff2d8' : '#e6f2de'} />
      {/* Leaf silhouette */}
      <path
        d="M16 40 C26 16, 62 10, 96 22 C84 44, 52 54, 16 40 Z"
        fill={variant === 'mosaic_virus' ? '#79b344' : '#4a9e33'}
        stroke="#2c6f1d"
        strokeWidth="1.4"
      />
      <path d="M18 39 Q56 29 92 24" stroke="#8ad468" strokeWidth="1.5" strokeLinecap="round" opacity="0.7" />
      <path d="M40 34 L34 22 M54 31 L50 18 M68 28 L66 17 M42 36 L44 47 M58 32 L62 43 M72 28 L76 38" stroke="#78c456" strokeWidth="1" opacity="0.65" />

      {variant === 'early_blight' && (
        <>
          <circle cx="44" cy="29" r="5" fill="#7a4419" />
          <circle cx="44" cy="29" r="2.8" fill="#a6692e" />
          <circle cx="64" cy="25" r="4.2" fill="#6f3c15" />
          <circle cx="64" cy="25" r="2.2" fill="#9c5f27" />
          <circle cx="56" cy="39" r="3.6" fill="#7a4419" />
          <circle cx="77" cy="31" r="3" fill="#6e3a16" />
        </>
      )}
      {variant === 'bacterial_spot' && (
        <>
          <circle cx="38" cy="31" r="2.4" fill="#593518" />
          <circle cx="47" cy="25" r="2" fill="#593518" />
          <circle cx="57" cy="30" r="2.6" fill="#693e1a" />
          <circle cx="64" cy="37" r="2" fill="#593518" />
          <circle cx="72" cy="25" r="2.2" fill="#693e1a" />
          <circle cx="80" cy="30" r="1.8" fill="#593518" />
          <circle cx="51" cy="38" r="1.8" fill="#693e1a" />
        </>
      )}
      {variant === 'mosaic_virus' && (
        <>
          <ellipse cx="38" cy="32" rx="7" ry="4" transform="rotate(-15 38 32)" fill="#e7df58" opacity="0.72" />
          <ellipse cx="55" cy="23" rx="6" ry="3.5" transform="rotate(10 55 23)" fill="#e8e264" opacity="0.72" />
          <ellipse cx="64" cy="35" rx="7" ry="3.8" transform="rotate(-8 64 35)" fill="#dfdb52" opacity="0.68" />
          <ellipse cx="78" cy="26" rx="5.5" ry="3" transform="rotate(18 78 26)" fill="#ebe56a" opacity="0.7" />
        </>
      )}
    </svg>
  );
}
