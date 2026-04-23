import { clsx } from 'clsx';
import { Check, Circle, AlertCircle, Info, AlertTriangle } from 'lucide-react';

// ============================================================================
// Progress Bar
// ============================================================================

interface ProgressBarProps {
  value: number; // 0-100
  variant?: 'default' | 'accent';
  size?: 'thin' | 'standard';
  showLabel?: boolean;
  animated?: boolean;
  className?: string;
}

export function ProgressBar({
  value,
  variant = 'default',
  size = 'standard',
  showLabel = false,
  animated = true,
  className,
}: ProgressBarProps) {
  const clampedValue = Math.min(100, Math.max(0, value));
  const height = size === 'thin' ? 'h-1' : 'h-2';

  return (
    <div className={clsx('w-full', className)}>
      {showLabel && (
        <div className="flex justify-between mb-1.5 text-sm">
          <span className="text-slate-400">Progress</span>
          <span className="text-slate-300 font-mono">{clampedValue}%</span>
        </div>
      )}
      <div className={clsx('w-full bg-white/10 rounded-full overflow-hidden', height)}>
        <div
          className={clsx(
            'h-full rounded-full transition-all duration-300 ease-out',
            variant === 'default'
              ? 'bg-gradient-to-r from-primary to-primary-light'
              : 'bg-gradient-to-r from-accent to-accent-light',
            animated && clampedValue < 100 && 'animate-pulse'
          )}
          style={{ width: `${clampedValue}%` }}
        />
      </div>
    </div>
  );
}

// ============================================================================
// Step Indicator
// ============================================================================

export type StepStatus = 'pending' | 'active' | 'completed' | 'error';

export interface Step {
  id: string;
  label: string;
  description?: string;
}

interface StepIndicatorProps {
  steps: Step[];
  currentStep: number;
  className?: string;
}

export function StepIndicator({ steps, currentStep, className }: StepIndicatorProps) {
  return (
    <div className={clsx('flex items-center w-full', className)}>
      {steps.map((step, index) => {
        const status: StepStatus =
          index < currentStep
            ? 'completed'
            : index === currentStep
            ? 'active'
            : 'pending';

        const isLast = index === steps.length - 1;

        return (
          <div key={step.id} className="flex items-center flex-1">
            <div className="flex flex-col items-center">
              {/* Circle */}
              <div
                className={clsx(
                  'w-8 h-8 rounded-full flex items-center justify-center text-sm font-medium',
                  'transition-all duration-200',
                  status === 'completed' && 'bg-accent text-white',
                  status === 'active' && 'bg-primary text-white shadow-glow-primary',
                  status === 'pending' && 'border-2 border-slate-600 text-slate-500'
                )}
              >
                {status === 'completed' ? (
                  <Check className="w-4 h-4" />
                ) : (
                  index + 1
                )}
              </div>
              {/* Label */}
              <div className="mt-2 text-center">
                <p
                  className={clsx(
                    'text-sm font-medium',
                    status === 'active' && 'text-white',
                    status === 'completed' && 'text-accent',
                    status === 'pending' && 'text-slate-500'
                  )}
                >
                  {step.label}
                </p>
                {step.description && (
                  <p className="text-xs text-slate-500 mt-0.5 hidden sm:block">
                    {step.description}
                  </p>
                )}
              </div>
            </div>
            {/* Connector line */}
            {!isLast && (
              <div
                className={clsx(
                  'flex-1 h-0.5 mx-3 mt-[-20px]',
                  index < currentStep ? 'bg-accent' : 'bg-slate-700'
                )}
              />
            )}
          </div>
        );
      })}
    </div>
  );
}

// ============================================================================
// Log Entry
// ============================================================================

export type LogLevel = 'info' | 'success' | 'warning' | 'error' | 'debug';

export interface LogEntry {
  id: string;
  timestamp: Date;
  level: LogLevel;
  message: string;
  details?: string;
}

interface LogEntryProps {
  entry: LogEntry;
  showTimestamp?: boolean;
  className?: string;
}

const levelConfig: Record<
  LogLevel,
  { icon: typeof Info; color: string; bgColor: string; label: string }
> = {
  info: {
    icon: Info,
    color: 'text-blue-400',
    bgColor: 'bg-blue-500/10',
    label: 'INFO',
  },
  success: {
    icon: Check,
    color: 'text-accent',
    bgColor: 'bg-accent/10',
    label: 'SUCCESS',
  },
  warning: {
    icon: AlertTriangle,
    color: 'text-amber-400',
    bgColor: 'bg-amber-500/10',
    label: 'WARN',
  },
  error: {
    icon: AlertCircle,
    color: 'text-red-400',
    bgColor: 'bg-red-500/10',
    label: 'ERROR',
  },
  debug: {
    icon: Circle,
    color: 'text-slate-500',
    bgColor: 'bg-slate-500/10',
    label: 'DEBUG',
  },
};

export function LogEntryItem({ entry, showTimestamp = true, className }: LogEntryProps) {
  const config = levelConfig[entry.level];
  const Icon = config.icon;
  const timeString = entry.timestamp.toLocaleTimeString('en-US', {
    hour12: false,
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  }) + '.' + entry.timestamp.getMilliseconds().toString().padStart(3, '0');

  return (
    <div
      className={clsx(
        'flex gap-3 p-3 rounded-lg border border-white/5',
        'bg-surface/50 backdrop-blur-sm',
        'hover:bg-surface transition-colors duration-150',
        className
      )}
    >
      {/* Level indicator */}
      <div
        className={clsx(
          'w-6 h-6 rounded flex items-center justify-center flex-shrink-0 mt-0.5',
          config.bgColor
        )}
      >
        <Icon className={clsx('w-3.5 h-3.5', config.color)} />
      </div>

      {/* Content */}
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2 flex-wrap">
          {showTimestamp && (
            <span className="text-xs font-mono text-slate-500">{timeString}</span>
          )}
          <span
            className={clsx(
              'text-xs font-mono font-medium px-1.5 py-0.5 rounded',
              config.bgColor,
              config.color
            )}
          >
            {config.label}
          </span>
        </div>
        <p className="text-sm text-slate-200 mt-1 break-words">{entry.message}</p>
        {entry.details && (
          <pre className="text-xs font-mono text-slate-400 mt-2 p-2 bg-black/30 rounded overflow-x-auto">
            {entry.details}
          </pre>
        )}
      </div>
    </div>
  );
}

// ============================================================================
// Operation Log (List of log entries)
// ============================================================================

interface OperationLogProps {
  entries: LogEntry[];
  maxHeight?: string;
  className?: string;
}

export function OperationLog({ entries, maxHeight = '400px', className }: OperationLogProps) {
  return (
    <div
      className={clsx(
        'flex flex-col gap-2 overflow-y-auto',
        className
      )}
      style={{ maxHeight }}
    >
      {entries.length === 0 ? (
        <div className="text-center py-8 text-slate-500">
          <Info className="w-8 h-8 mx-auto mb-2 opacity-50" />
          <p className="text-sm">No log entries yet</p>
        </div>
      ) : (
        entries.map((entry) => <LogEntryItem key={entry.id} entry={entry} />)
      )}
    </div>
  );
}

// ============================================================================
// Live Progress Card (Combined progress + log)
// ============================================================================

interface LiveProgressCardProps {
  title: string;
  steps: Step[];
  currentStep: number;
  logEntries: LogEntry[];
  progress: number;
  status: 'running' | 'completed' | 'error';
  className?: string;
}

export function LiveProgressCard({
  title,
  steps,
  currentStep,
  logEntries,
  progress,
  status,
  className,
}: LiveProgressCardProps) {
  return (
    <div
      className={clsx(
        'rounded-xl border border-white/10 bg-surface/80 backdrop-blur-xl',
        'p-4 sm:p-6',
        className
      )}
    >
      {/* Header */}
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-semibold text-white">{title}</h3>
        <span
          className={clsx(
            'px-2.5 py-1 rounded-full text-xs font-medium',
            status === 'running' && 'bg-primary/20 text-primary-light',
            status === 'completed' && 'bg-accent/20 text-accent',
            status === 'error' && 'bg-red-500/20 text-red-400'
          )}
        >
          {status === 'running' && '● Running'}
          {status === 'completed' && '✓ Completed'}
          {status === 'error' && '✕ Failed'}
        </span>
      </div>

      {/* Progress bar */}
      <div className="mb-6">
        <ProgressBar value={progress} animated={status === 'running'} />
      </div>

      {/* Steps */}
      <div className="mb-6 overflow-x-auto pb-2">
        <StepIndicator steps={steps} currentStep={currentStep} />
      </div>

      {/* Log */}
      <div className="border-t border-white/5 pt-4">
        <h4 className="text-sm font-medium text-slate-400 mb-3">Operation Log</h4>
        <OperationLog entries={logEntries} maxHeight="200px" />
      </div>
    </div>
  );
}
