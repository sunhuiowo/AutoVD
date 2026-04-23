import { clsx } from 'clsx';

interface LogoProps {
  variant?: 'full' | 'icon' | 'wordmark';
  size?: 'sm' | 'md' | 'lg' | 'xl';
  className?: string;
}

// Logo mark SVG - Abstract "VD" with data flow lines
const LogoMark = ({ className }: { className?: string }) => (
  <svg
    viewBox="0 0 32 32"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
    className={className}
  >
    <defs>
      <linearGradient id="logoGradient" x1="0%" y1="0%" x2="100%" y2="100%">
        <stop offset="0%" stopColor="#7C3AED" />
        <stop offset="100%" stopColor="#8B5CF6" />
      </linearGradient>
      <linearGradient id="accentGradient" x1="0%" y1="0%" x2="100%" y2="100%">
        <stop offset="0%" stopColor="#10B981" />
        <stop offset="100%" stopColor="#34D399" />
      </linearGradient>
    </defs>
    {/* Outer ring / data flow path */}
    <path
      d="M6 16C6 9.373 11.373 4 18 4C24.627 4 28 9.373 28 16"
      stroke="url(#logoGradient)"
      strokeWidth="2.5"
      strokeLinecap="round"
      fill="none"
    />
    {/* Inner V shape */}
    <path
      d="M10 20L16 10L22 20"
      stroke="url(#logoGradient)"
      strokeWidth="2.5"
      strokeLinecap="round"
      strokeLinejoin="round"
      fill="none"
    />
    {/* Accent dot - represents "auto" active element */}
    <circle cx="24" cy="24" r="3" fill="url(#accentGradient)">
      <animate
        attributeName="opacity"
        values="1;0.5;1"
        dur="2s"
        repeatCount="indefinite"
      />
    </circle>
    {/* Connection lines suggesting data flow */}
    <path
      d="M18 4V10"
      stroke="url(#logoGradient)"
      strokeWidth="1.5"
      strokeLinecap="round"
      strokeDasharray="2 2"
      opacity="0.6"
    />
  </svg>
);

// Wordmark text
const Wordmark = ({ className }: { className?: string }) => (
  <span className={clsx('font-bold tracking-tight', className)}>
    <span className="text-slate-400 font-medium">auto</span>
    <span className="bg-gradient-to-r from-primary to-primary-light bg-clip-text text-transparent">
      VD
    </span>
  </span>
);

export function Logo({ variant = 'full', size = 'md', className }: LogoProps) {
  const sizeClasses = {
    sm: { icon: 'w-6 h-6', text: 'text-lg', iconOnly: 'w-6 h-6' },
    md: { icon: 'w-8 h-8', text: 'text-xl', iconOnly: 'w-8 h-8' },
    lg: { icon: 'w-10 h-10', text: 'text-2xl', iconOnly: 'w-10 h-10' },
    xl: { icon: 'w-12 h-12', text: 'text-3xl', iconOnly: 'w-12 h-12' },
  };

  const s = sizeClasses[size];

  if (variant === 'icon') {
    return (
      <LogoMark className={clsx(s.iconOnly, className)} />
    );
  }

  if (variant === 'wordmark') {
    return (
      <Wordmark className={clsx(s.text, className)} />
    );
  }

  // full - icon + wordmark
  return (
    <div className={clsx('flex items-center gap-2', className)}>
      <LogoMark className={s.icon} />
      <Wordmark className={s.text} />
    </div>
  );
}

// Favicon SVG component
export function Favicon({ className }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 32 32"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
    >
      <rect width="32" height="32" rx="6" fill="#0A0A0F" />
      <defs>
        <linearGradient id="faviconGradient" x1="4" y1="4" x2="28" y2="28">
          <stop offset="0%" stopColor="#7C3AED" />
          <stop offset="100%" stopColor="#8B5CF6" />
        </linearGradient>
        <linearGradient id="faviconAccent" x1="20" y1="20" x2="28" y2="28">
          <stop offset="0%" stopColor="#10B981" />
          <stop offset="100%" stopColor="#34D399" />
        </linearGradient>
      </defs>
      <path
        d="M8 22L14 10L20 22"
        stroke="url(#faviconGradient)"
        strokeWidth="3"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <circle cx="23" cy="23" r="4" fill="url(#faviconAccent)" />
    </svg>
  );
}
