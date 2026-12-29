import kisanLogo from '../assets/kisanai-logo.svg';

interface KisanLogoProps {
  className?: string;
  compact?: boolean;
}

export function KisanLogo({ className = '', compact = false }: KisanLogoProps) {
  return (
    <img
      src={kisanLogo}
      alt="KisanAI — Smart Agricultural Advisory"
      className={className}
      style={{
        display: 'block',
        width: compact ? 136 : 186,
        height: 'auto',
        margin: compact ? 0 : '0 auto',
      }}
    />
  );
}
