import { useState } from 'react';
import { clsx } from 'clsx';
import { Minus, Plus } from 'lucide-react';

interface DedupSliderParamProps {
  label: string;
  value: number;
  onChange: (value: number) => void;
  min: number;
  max: number;
  step?: number;
  formatValue?: (value: number) => string;
}

export function DedupSliderParam({
  label,
  value,
  onChange,
  min,
  max,
  step = 1,
  formatValue = (v) => v.toString(),
}: DedupSliderParamProps) {
  const [isEditing, setIsEditing] = useState(false);
  const [inputValue, setInputValue] = useState(value.toString());

  const percent = ((value - min) / (max - min)) * 100;

  const handleSliderChange = (newValue: number) => {
    onChange(newValue);
  };

  const startEditing = () => {
    setIsEditing(true);
    setInputValue(value.toString());
  };

  const commitEdit = () => {
    const numValue = parseFloat(inputValue);
    if (!isNaN(numValue)) {
      const clampedValue = Math.max(min, Math.min(max, numValue));
      onChange(Math.round(clampedValue / step) * step);
    }
    setIsEditing(false);
  };

  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-center justify-between">
        <span className="text-xs text-slate-400">{label}</span>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => handleSliderChange(Math.max(min, value - step))}
            disabled={value <= min}
            className="w-6 h-6 rounded bg-white/5 border border-white/10 flex items-center justify-center hover:bg-white/10 disabled:opacity-30"
          >
            <Minus className="w-3 h-3 text-slate-400" />
          </button>

          {isEditing ? (
            <input
              type="number"
              value={inputValue}
              onChange={(e) => setInputValue(e.target.value)}
              onBlur={commitEdit}
              onKeyDown={(e) => e.key === 'Enter' && commitEdit()}
              autoFocus
              className="w-14 h-7 px-2 text-center bg-background border border-primary rounded text-white text-xs"
            />
          ) : (
            <button
              type="button"
              onClick={startEditing}
              className="px-2 py-1 text-xs text-primary-light hover:bg-white/10 rounded"
            >
              {formatValue(value)}
            </button>
          )}

          <button
            type="button"
            onClick={() => handleSliderChange(Math.min(max, value + step))}
            disabled={value >= max}
            className="w-6 h-6 rounded bg-white/5 border border-white/10 flex items-center justify-center hover:bg-white/10 disabled:opacity-30"
          >
            <Plus className="w-3 h-3 text-slate-400" />
          </button>
        </div>
      </div>

      {/* Slider track */}
      <div className="relative h-2 px-1">
        <div className="absolute inset-0 top-1/2 -translate-y-1/2 bg-white/10 rounded-full" />
        <div
          className="absolute top-1/2 -translate-y-1/2 h-2 rounded-full bg-gradient-to-r from-primary to-primary-light"
          style={{ width: `${percent}%` }}
        />
        <input
          type="range"
          min={min}
          max={max}
          step={step}
          value={value}
          onChange={(e) => handleSliderChange(Number(e.target.value))}
          className="absolute inset-0 w-full h-full opacity-0 cursor-pointer"
        />
      </div>
    </div>
  );
}