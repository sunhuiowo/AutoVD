import { useState, type ReactNode } from 'react';
import { clsx } from 'clsx';
import { X, ChevronDown, RotateCcw, Plus, Minus } from 'lucide-react';

// ============================================================================
// Filter Chip
// ============================================================================

interface FilterChipProps {
  label: string;
  selected?: boolean;
  onClick?: () => void;
  onRemove?: () => void;
  icon?: ReactNode;
  className?: string;
}

export function FilterChip({
  label,
  selected = false,
  onClick,
  onRemove,
  icon,
  className,
}: FilterChipProps) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={clsx(
        'inline-flex items-center gap-1.5 h-8 px-3 rounded-full',
        'text-sm font-medium transition-all duration-150',
        'border focus:outline-none focus:ring-2 focus:ring-primary focus:ring-offset-2 focus:ring-offset-background',
        selected
          ? 'bg-primary text-white border-primary'
          : 'bg-transparent text-slate-400 border border-slate-600 hover:border-slate-500 hover:text-slate-200',
        className
      )}
    >
      {icon && <span className="flex-shrink-0">{icon}</span>}
      {label}
      {selected && onRemove ? (
        <span
          onClick={(e) => {
            e.stopPropagation();
            onRemove();
          }}
          className="ml-0.5 hover:bg-white/20 rounded-full p-0.5"
        >
          <X className="w-3 h-3" />
        </span>
      ) : null}
    </button>
  );
}

// ============================================================================
// Filter Bar
// ============================================================================

interface FilterBarProps {
  children: ReactNode;
  className?: string;
}

export function FilterBar({ children, className }: FilterBarProps) {
  return (
    <div
      className={clsx(
        'flex flex-wrap gap-2 p-4 rounded-xl',
        'bg-surface/50 backdrop-blur-xl border border-white/5',
        'sticky top-0 z-20',
        className
      )}
    >
      {children}
    </div>
  );
}

// ============================================================================
// Range Slider with Manual Adjustment
// ============================================================================

interface RangeSliderProps {
  min: number;
  max: number;
  value: [number, number];
  onChange: (value: [number, number]) => void;
  step?: number;
  label?: string;
  formatValue?: (value: number) => string;
  className?: string;
}

export function RangeSlider({
  min,
  max,
  value,
  onChange,
  step = 1,
  label,
  formatValue = (v) => v.toString(),
  className,
}: RangeSliderProps) {
  const [isEditing, setIsEditing] = useState<'min' | 'max' | null>(null);
  const [inputValue, setInputValue] = useState('');

  const handleSliderChange = (index: 0 | 1, newValue: number) => {
    const newRange: [number, number] = [...value] as [number, number];
    newRange[index] = newValue;

    // Ensure min <= max
    if (index === 0 && newValue > value[1]) {
      newRange[0] = value[1];
    } else if (index === 1 && newValue < value[0]) {
      newRange[1] = value[0];
    } else {
      newRange[index] = newValue;
    }

    onChange(newRange);
  };

  const startEditing = (index: 'min' | 'max') => {
    setIsEditing(index);
    setInputValue(value[index === 'min' ? 0 : 1].toString());
  };

  const commitEdit = () => {
    if (isEditing === null) return;

    const numValue = parseFloat(inputValue);
    if (!isNaN(numValue)) {
      const clampedValue = Math.max(min, Math.min(max, numValue));
      handleSliderChange(isEditing === 'min' ? 0 : 1, Math.round(clampedValue / step) * step);
    }
    setIsEditing(null);
  };

  const resetToDefault = () => {
    onChange([min, max]);
  };

  const leftPercent = ((value[0] - min) / (max - min)) * 100;
  const rightPercent = ((value[1] - min) / (max - min)) * 100;

  return (
    <div className={clsx('flex flex-col gap-3', className)}>
      {label && (
        <div className="flex items-center justify-between">
          <span className="text-sm font-medium text-slate-300">{label}</span>
          <button
            onClick={resetToDefault}
            className="text-xs text-slate-500 hover:text-slate-300 flex items-center gap-1"
          >
            <RotateCcw className="w-3 h-3" />
            Reset
          </button>
        </div>
      )}

      {/* Value display / edit */}
      <div className="flex items-center justify-center gap-4">
        <button
          onClick={() => handleSliderChange(0, value[0] - step)}
          disabled={value[0] <= min}
          className="w-8 h-8 rounded-lg bg-white/5 border border-white/10 flex items-center justify-center hover:bg-white/10 disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
        >
          <Minus className="w-4 h-4 text-slate-400" />
        </button>

        <div className="flex items-center gap-2 font-mono text-sm">
          {isEditing === 'min' ? (
            <input
              type="number"
              value={inputValue}
              onChange={(e) => setInputValue(e.target.value)}
              onBlur={commitEdit}
              onKeyDown={(e) => e.key === 'Enter' && commitEdit()}
              autoFocus
              className="w-16 h-8 px-2 text-center bg-background border border-primary rounded text-white focus:outline-none"
            />
          ) : (
            <button
              onClick={() => startEditing('min')}
              className="px-2 py-1 rounded hover:bg-white/10 text-primary-light"
            >
              {formatValue(value[0])}
            </button>
          )}

          <span className="text-slate-500">—</span>

          {isEditing === 'max' ? (
            <input
              type="number"
              value={inputValue}
              onChange={(e) => setInputValue(e.target.value)}
              onBlur={commitEdit}
              onKeyDown={(e) => e.key === 'Enter' && commitEdit()}
              autoFocus
              className="w-16 h-8 px-2 text-center bg-background border border-primary rounded text-white focus:outline-none"
            />
          ) : (
            <button
              onClick={() => startEditing('max')}
              className="px-2 py-1 rounded hover:bg-white/10 text-primary-light"
            >
              {formatValue(value[1])}
            </button>
          )}
        </div>

        <button
          onClick={() => handleSliderChange(1, value[1] + step)}
          disabled={value[1] >= max}
          className="w-8 h-8 rounded-lg bg-white/5 border border-white/10 flex items-center justify-center hover:bg-white/10 disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
        >
          <Plus className="w-4 h-4 text-slate-400" />
        </button>
      </div>

      {/* Slider track */}
      <div className="relative h-2 px-2">
        {/* Track background */}
        <div className="absolute inset-0 top-1/2 -translate-y-1/2 bg-white/10 rounded-full" />

        {/* Active range */}
        <div
          className="absolute top-1/2 -translate-y-1/2 h-2 rounded-full bg-gradient-to-r from-primary to-primary-light"
          style={{
            left: `${leftPercent}%`,
            right: `${100 - rightPercent}%`,
          }}
        />

        {/* Min thumb */}
        <input
          type="range"
          min={min}
          max={max}
          step={step}
          value={value[0]}
          onChange={(e) => handleSliderChange(0, Number(e.target.value))}
          className="absolute inset-0 w-full h-full opacity-0 cursor-pointer"
        />

        {/* Min thumb indicator */}
        <div
          className="absolute top-1/2 -translate-y-1/2 w-5 h-5 bg-white rounded-full border-2 border-primary shadow-lg pointer-events-none"
          style={{ left: `calc(${leftPercent}% - 10px)` }}
        />

        {/* Max thumb indicator */}
        <div
          className="absolute top-1/2 -translate-y-1/2 w-5 h-5 bg-white rounded-full border-2 border-primary shadow-lg pointer-events-none"
          style={{ left: `calc(${rightPercent}% - 10px)` }}
        />
      </div>
    </div>
  );
}

// ============================================================================
// Select Filter
// ============================================================================

interface SelectOption {
  value: string;
  label: string;
}

interface SelectFilterProps {
  options: SelectOption[];
  value: string | null;
  onChange: (value: string | null) => void;
  label?: string;
  placeholder?: string;
  className?: string;
}

export function SelectFilter({
  options,
  value,
  onChange,
  label,
  placeholder = 'Select...',
  className,
}: SelectFilterProps) {
  const [isOpen, setIsOpen] = useState(false);
  const selectedOption = options.find((opt) => opt.value === value);

  return (
    <div className={clsx('relative', className)}>
      {label && (
        <span className="block text-sm font-medium text-slate-400 mb-1.5">{label}</span>
      )}

      <button
        type="button"
        onClick={() => setIsOpen(!isOpen)}
        className={clsx(
          'w-full h-10 px-4 rounded-lg',
          'flex items-center justify-between gap-2',
          'bg-white/5 border border-white/10',
          'text-left text-sm',
          'hover:bg-white/10 transition-colors',
          'focus:outline-none focus:ring-2 focus:ring-primary',
          selectedOption ? 'text-white' : 'text-slate-400'
        )}
      >
        <span>{selectedOption?.label || placeholder}</span>
        <ChevronDown
          className={clsx(
            'w-4 h-4 text-slate-400 transition-transform',
            isOpen && 'rotate-180'
          )}
        />
      </button>

      {isOpen && (
        <>
          <div className="fixed inset-0 z-10" onClick={() => setIsOpen(false)} />
          <div className="absolute top-full left-0 right-0 mt-2 py-2 rounded-lg bg-surface border border-white/10 shadow-xl z-20">
            {selectedOption && (
              <button
                onClick={() => {
                  onChange(null);
                  setIsOpen(false);
                }}
                className="w-full px-4 py-2 text-left text-sm text-slate-400 hover:bg-white/5 hover:text-slate-200"
              >
                Clear selection
              </button>
            )}
            {options.map((option) => (
              <button
                key={option.value}
                onClick={() => {
                  onChange(option.value);
                  setIsOpen(false);
                }}
                className={clsx(
                  'w-full px-4 py-2 text-left text-sm',
                  'hover:bg-white/5 transition-colors',
                  option.value === value ? 'text-primary' : 'text-slate-200'
                )}
              >
                {option.label}
              </button>
            ))}
          </div>
        </>
      )}
    </div>
  );
}

// ============================================================================
// Toggle Filter
// ============================================================================

interface ToggleFilterProps {
  label: string;
  description?: string;
  checked: boolean;
  onChange: (checked: boolean) => void;
  className?: string;
}

export function ToggleFilter({
  label,
  description,
  checked,
  onChange,
  className,
}: ToggleFilterProps) {
  return (
    <label
      className={clsx(
        'flex items-start gap-3 cursor-pointer',
        className
      )}
    >
      <div className="relative mt-0.5">
        <input
          type="checkbox"
          checked={checked}
          onChange={(e) => onChange(e.target.checked)}
          className="sr-only"
        />
        <div
          className={clsx(
            'w-10 h-6 rounded-full transition-colors duration-200',
            checked ? 'bg-primary' : 'bg-slate-600'
          )}
        />
        <div
          className={clsx(
            'absolute top-1 w-4 h-4 bg-white rounded-full transition-transform duration-200',
            checked ? 'translate-x-5' : 'translate-x-1'
          )}
        />
      </div>
      <div>
        <span className="text-sm font-medium text-slate-200">{label}</span>
        {description && (
          <p className="text-xs text-slate-500 mt-0.5">{description}</p>
        )}
      </div>
    </label>
  );
}

// ============================================================================
// Filter Section (Collapsible)
// ============================================================================

interface FilterSectionProps {
  title: string;
  children: ReactNode;
  defaultOpen?: boolean;
  className?: string;
}

export function FilterSection({
  title,
  children,
  defaultOpen = true,
  className,
}: FilterSectionProps) {
  const [isOpen, setIsOpen] = useState(defaultOpen);

  return (
    <div className={clsx('border border-white/5 rounded-lg overflow-hidden', className)}>
      <button
        type="button"
        onClick={() => setIsOpen(!isOpen)}
        className="w-full px-4 py-3 flex items-center justify-between bg-white/5 hover:bg-white/10 transition-colors"
      >
        <span className="text-sm font-medium text-slate-200">{title}</span>
        <ChevronDown
          className={clsx(
            'w-4 h-4 text-slate-400 transition-transform',
            isOpen && 'rotate-180'
          )}
        />
      </button>
      {isOpen && <div className="p-4">{children}</div>}
    </div>
  );
}
