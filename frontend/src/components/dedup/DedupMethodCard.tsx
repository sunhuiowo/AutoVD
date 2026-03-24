import { useState, type ReactNode } from 'react';
import { clsx } from 'clsx';
import { ChevronDown, ChevronUp } from 'lucide-react';

interface DedupMethodCardProps {
  id: string;
  name: string;
  description?: string;
  enabled: boolean;
  onToggle: (enabled: boolean) => void;
  params?: ReactNode;
  defaultExpanded?: boolean;
}

export function DedupMethodCard({
  id: _id,
  name,
  description,
  enabled,
  onToggle,
  params,
  defaultExpanded = false,
}: DedupMethodCardProps) {
  const [expanded, setExpanded] = useState(defaultExpanded);

  return (
    <div
      className={clsx(
        'rounded-xl border transition-all duration-200',
        enabled
          ? 'bg-white/5 border-primary/30'
          : 'bg-surface border-white/10 opacity-60'
      )}
    >
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3">
        <div className="flex items-center gap-3">
          {/* Toggle */}
          <button
            type="button"
            onClick={() => onToggle(!enabled)}
            className={clsx(
              'w-10 h-6 rounded-full transition-colors duration-200 relative',
              enabled ? 'bg-primary' : 'bg-slate-600'
            )}
          >
            <div
              className={clsx(
                'absolute top-1 w-4 h-4 bg-white rounded-full transition-transform duration-200',
                enabled ? 'translate-x-5' : 'translate-x-1'
              )}
            />
          </button>

          <div>
            <h4 className="text-sm font-medium text-white">{name}</h4>
            {description && (
              <p className="text-xs text-slate-500">{description}</p>
            )}
          </div>
        </div>

        {/* Expand/Collapse */}
        {params && (
          <button
            type="button"
            onClick={() => setExpanded(!expanded)}
            className="flex items-center gap-1 text-xs text-slate-400 hover:text-slate-300"
          >
            {expanded ? (
              <>
                <ChevronUp className="w-4 h-4" />
                收起
              </>
            ) : (
              <>
                <ChevronDown className="w-4 h-4" />
                展开
              </>
            )}
          </button>
        )}
      </div>

      {/* Params Panel */}
      {params && expanded && (
        <div className="px-4 pb-4 pt-2 border-t border-white/5">
          {params}
        </div>
      )}
    </div>
  );
}