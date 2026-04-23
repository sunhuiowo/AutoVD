import { forwardRef, type ButtonHTMLAttributes, type ReactNode } from 'react';
import { clsx } from 'clsx';
import { Loader2 } from 'lucide-react';

export type ButtonVariant = 'primary' | 'secondary' | 'ghost' | 'accent' | 'destructive';
export type ButtonSize = 'sm' | 'md' | 'lg';

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  isLoading?: boolean;
  leftIcon?: ReactNode;
  rightIcon?: ReactNode;
  fullWidth?: boolean;
}

const variantClasses: Record<ButtonVariant, string> = {
  primary: [
    'bg-primary',
    'text-white',
    'hover:bg-primary-light',
    'active:bg-primary-dark',
    'shadow-glow-primary',
    'hover:shadow-glow-primary',
  ].join(' '),
  secondary: [
    'bg-primary/10',
    'border border-primary/30',
    'text-primary-light',
    'hover:bg-primary/20',
    'hover:border-primary/50',
  ].join(' '),
  ghost: [
    'bg-transparent',
    'text-slate-400',
    'hover:bg-white/5',
    'hover:text-slate-200',
  ].join(' '),
  accent: [
    'bg-accent',
    'text-white',
    'hover:bg-accent-light',
    'active:bg-accent-dark',
    'shadow-glow-accent',
    'hover:shadow-glow-accent',
  ].join(' '),
  destructive: [
    'bg-destructive',
    'text-white',
    'hover:bg-red-600',
    'active:bg-red-700',
  ].join(' '),
};

const sizeClasses: Record<ButtonSize, string> = {
  sm: 'h-8 px-3 py-1.5 text-sm gap-1.5',
  md: 'h-10 px-4 py-2 text-base gap-2',
  lg: 'h-12 px-6 py-3 text-lg gap-2.5',
};

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  (
    {
      variant = 'primary',
      size = 'md',
      isLoading = false,
      leftIcon,
      rightIcon,
      fullWidth = false,
      disabled,
      className,
      children,
      ...props
    },
    ref
  ) => {
    const isDisabled = disabled || isLoading;

    return (
      <button
        ref={ref}
        disabled={isDisabled}
        className={clsx(
          // Base styles
          [
            'inline-flex items-center justify-center',
            'font-medium',
            'rounded-lg',
            'transition-all duration-150',
            'ease-out',
            'focus:outline-none focus:ring-2 focus:ring-primary focus:ring-offset-2 focus:ring-offset-background',
            'focus:ring-offset-2px',
            'disabled:opacity-50 disabled:cursor-not-allowed disabled:pointer-events-none',
            'active:scale-[0.98]',
          ],
          // Variant
          variantClasses[variant],
          // Size
          sizeClasses[size],
          // Width
          fullWidth && 'w-full',
          // Custom
          className
        )}
        {...props}
      >
        {isLoading ? (
          <>
            <Loader2 className="w-4 h-4 animate-spin" />
            <span className="sr-only">Loading</span>
          </>
        ) : (
          <>
            {leftIcon && <span className="flex-shrink-0">{leftIcon}</span>}
            {children}
            {rightIcon && <span className="flex-shrink-0">{rightIcon}</span>}
          </>
        )}
      </button>
    );
  }
);

Button.displayName = 'Button';
