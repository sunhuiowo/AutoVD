import { useState, useEffect } from 'react';
import { Button } from '../components/ui/Button';
import {
  ProgressBar,
  StepIndicator,
  OperationLog,
  LiveProgressCard,
  type LogEntry,
  type Step,
} from '../components/ui/Progress';
import {
  FilterBar,
  FilterChip,
  RangeSlider,
  SelectFilter,
  ToggleFilter,
  FilterSection,
} from '../components/ui/Filter';
import { Logo, Favicon } from '../components/Logo';
import {
  Play,
  Upload,
  Database,
  ChevronRight,
} from 'lucide-react';

export function Showcase() {
  // ========== LOGO SECTION ==========
  return (
    <div className="space-y-8 pb-12">
      {/* Section Header */}
      <div className="border-b border-white/10 pb-4">
        <h1 className="text-3xl font-bold text-white mb-2">autoVD Design System</h1>
        <p className="text-slate-400">
          AI-inspired dark theme with purple primary and green accent colors
        </p>
      </div>

      {/* ========== LOGO SECTION ========== */}
      <section className="space-y-4">
        <h2 className="text-xl font-semibold text-white flex items-center gap-2">
          <span className="text-primary">01</span> Logo
        </h2>
        <div className="glass rounded-xl p-6">
          <p className="text-sm text-slate-400 mb-4">
            The autoVD logo represents automated visual data with a stylized "VD" monogram and flowing data streams.
          </p>
          <div className="flex flex-wrap items-center gap-8">
            <div className="text-center">
              <div className="w-20 h-20 bg-surface rounded-xl flex items-center justify-center mb-2 mx-auto">
                <Logo variant="icon" size="lg" />
              </div>
              <span className="text-xs text-slate-500">Icon</span>
            </div>
            <div className="text-center">
              <Logo variant="wordmark" size="xl" />
              <p className="text-xs text-slate-500 mt-1">Wordmark</p>
            </div>
            <div className="text-center">
              <div className="p-4 rounded-xl">
                <Logo variant="full" size="lg" />
              </div>
              <p className="text-xs text-slate-500">Full Logo</p>
            </div>
            <div className="text-center">
              <Favicon className="w-12 h-12 mx-auto" />
              <p className="text-xs text-slate-500">Favicon</p>
            </div>
          </div>
        </div>
      </section>

      {/* ========== COLOR SECTION ========== */}
      <section className="space-y-4">
        <h2 className="text-xl font-semibold text-white flex items-center gap-2">
          <span className="text-primary">02</span> Colors
        </h2>
        <div className="glass rounded-xl p-6">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            {/* Primary */}
            <div>
              <div className="h-16 rounded-lg bg-primary mb-2" />
              <p className="text-sm font-medium text-white">Primary</p>
              <p className="text-xs text-slate-500">#7C3AED</p>
            </div>
            <div>
              <div className="h-16 rounded-lg bg-primary-light mb-2" />
              <p className="text-sm font-medium text-white">Primary Light</p>
              <p className="text-xs text-slate-500">#8B5CF6</p>
            </div>
            {/* Accent */}
            <div>
              <div className="h-16 rounded-lg bg-accent mb-2" />
              <p className="text-sm font-medium text-white">Accent</p>
              <p className="text-xs text-slate-500">#10B981</p>
            </div>
            <div>
              <div className="h-16 rounded-lg bg-accent-light mb-2" />
              <p className="text-sm font-medium text-white">Accent Light</p>
              <p className="text-xs text-slate-500">#34D399</p>
            </div>
            {/* Backgrounds */}
            <div>
              <div className="h-16 rounded-lg bg-background border border-white/10 mb-2" />
              <p className="text-sm font-medium text-white">Background</p>
              <p className="text-xs text-slate-500">#0A0A0F</p>
            </div>
            <div>
              <div className="h-16 rounded-lg bg-surface mb-2" />
              <p className="text-sm font-medium text-white">Surface</p>
              <p className="text-xs text-slate-500">#12121A</p>
            </div>
            <div>
              <div className="h-16 rounded-lg bg-surface-elevated mb-2" />
              <p className="text-sm font-medium text-white">Surface Elevated</p>
              <p className="text-xs text-slate-500">#1A1A24</p>
            </div>
            <div>
              <div className="h-16 rounded-lg bg-destructive mb-2" />
              <p className="text-sm font-medium text-white">Destructive</p>
              <p className="text-xs text-slate-500">#EF4444</p>
            </div>
          </div>
        </div>
      </section>

      {/* ========== BUTTON SECTION ========== */}
      <section className="space-y-4">
        <h2 className="text-xl font-semibold text-white flex items-center gap-2">
          <span className="text-primary">03</span> Buttons
        </h2>
        <div className="glass rounded-xl p-6 space-y-6">
          {/* Variants */}
          <div>
            <p className="text-sm text-slate-400 mb-3">Variants</p>
            <div className="flex flex-wrap gap-3">
              <Button variant="primary">Primary</Button>
              <Button variant="secondary">Secondary</Button>
              <Button variant="ghost">Ghost</Button>
              <Button variant="accent">Accent</Button>
              <Button variant="destructive">Destructive</Button>
            </div>
          </div>

          {/* Sizes */}
          <div>
            <p className="text-sm text-slate-400 mb-3">Sizes</p>
            <div className="flex flex-wrap items-center gap-3">
              <Button size="sm">Small</Button>
              <Button size="md">Medium</Button>
              <Button size="lg">Large</Button>
            </div>
          </div>

          {/* With Icons */}
          <div>
            <p className="text-sm text-slate-400 mb-3">With Icons</p>
            <div className="flex flex-wrap gap-3">
              <Button variant="primary" leftIcon={<Play className="w-4 h-4" />}>
                Start Processing
              </Button>
              <Button variant="accent" leftIcon={<Upload className="w-4 h-4" />}>
                Upload Dataset
              </Button>
              <Button variant="secondary" rightIcon={<ChevronRight className="w-4 h-4" />}>
                View More
              </Button>
            </div>
          </div>

          {/* States */}
          <div>
            <p className="text-sm text-slate-400 mb-3">States</p>
            <div className="flex flex-wrap gap-3">
              <Button variant="primary" isLoading>
                Loading
              </Button>
              <Button variant="primary" disabled>
                Disabled
              </Button>
            </div>
          </div>
        </div>
      </section>

      {/* ========== PROGRESS SECTION ========== */}
      <section className="space-y-4">
        <h2 className="text-xl font-semibold text-white flex items-center gap-2">
          <span className="text-primary">04</span> Progress & Logging
        </h2>
        <div className="glass rounded-xl p-6 space-y-6">
          {/* Progress Bar */}
          <div className="space-y-4">
            <p className="text-sm text-slate-400">Progress Bar</p>
            <ProgressBar value={65} showLabel />
          </div>

          {/* Step Indicator */}
          <div className="space-y-4">
            <p className="text-sm text-slate-400">Step Indicator</p>
            <StepIndicatorDemo />
          </div>

          {/* Log Entries */}
          <div className="space-y-4">
            <p className="text-sm text-slate-400">Log Entries</p>
            <LogDemo />
          </div>

          {/* Combined Card */}
          <div className="space-y-4">
            <p className="text-sm text-slate-400">Live Progress Card</p>
            <LiveProgressCardDemo />
          </div>
        </div>
      </section>

      {/* ========== FILTER SECTION ========== */}
      <section className="space-y-4">
        <h2 className="text-xl font-semibold text-white flex items-center gap-2">
          <span className="text-primary">05</span> Filter Controls
        </h2>
        <div className="glass rounded-xl p-6 space-y-6">
          {/* Filter Bar with Chips */}
          <div className="space-y-4">
            <p className="text-sm text-slate-400">Filter Bar</p>
            <FilterBar>
              <FilterChip
                label="Images"
                selected
                icon={<Database className="w-3 h-3" />}
              />
              <FilterChip label="YOLO" />
              <FilterChip label="COCO" />
              <FilterChip label="VOC" />
            </FilterBar>
          </div>

          {/* Range Slider */}
          <div className="space-y-4">
            <p className="text-sm text-slate-400">Range Slider with Manual Adjustment</p>
            <RangeSliderDemo />
          </div>

          {/* Select Filter */}
          <div className="space-y-4">
            <p className="text-sm text-slate-400">Select Filter</p>
            <SelectFilterDemo />
          </div>

          {/* Toggle Filter */}
          <div className="space-y-4">
            <p className="text-sm text-slate-400">Toggle Filter</p>
            <div className="space-y-3">
              <ToggleFilter
                label="Show Processed Only"
                description="Display datasets that have been converted to YOLO format"
                checked={true}
                onChange={(c) => console.log('Toggle:', c)}
              />
              <ToggleFilter
                label="Include Archived"
                checked={false}
                onChange={(c) => console.log('Toggle:', c)}
              />
            </div>
          </div>

          {/* Collapsible Section */}
          <div className="space-y-4">
            <p className="text-sm text-slate-400">Collapsible Sections</p>
            <FilterSection title="Advanced Filters">
              <div className="grid grid-cols-2 gap-4">
                <RangeSliderDemo label="Confidence Threshold" />
                <RangeSliderDemo label="Image Size" />
              </div>
            </FilterSection>
          </div>
        </div>
      </section>
    </div>
  );
}

// ========== DEMO SUB-COMPONENTS ==========

function StepIndicatorDemo() {
  const [currentStep, setCurrentStep] = useState(1);
  const steps: Step[] = [
    { id: '1', label: 'Upload', description: 'Upload dataset' },
    { id: '2', label: 'Validate', description: 'Validate format' },
    { id: '3', label: 'Convert', description: 'Convert to YOLO' },
    { id: '4', label: 'Import', description: 'Import to pool' },
  ];

  return (
    <div className="space-y-4">
      <StepIndicator steps={steps} currentStep={currentStep} />
      <div className="flex gap-2">
        <Button size="sm" variant="ghost" onClick={() => setCurrentStep(Math.max(0, currentStep - 1))}>
          Previous
        </Button>
        <Button size="sm" variant="ghost" onClick={() => setCurrentStep(Math.min(steps.length - 1, currentStep + 1))}>
          Next
        </Button>
      </div>
    </div>
  );
}

function LogDemo() {
  const [logs] = useState<LogEntry[]>([
    {
      id: '1',
      timestamp: new Date(Date.now() - 3000),
      level: 'info',
      message: 'Dataset upload started',
    },
    {
      id: '2',
      timestamp: new Date(Date.now() - 2000),
      level: 'success',
      message: 'File validation passed',
      details: 'Format: COCO, Size: 1.2GB, Images: 5000',
    },
    {
      id: '3',
      timestamp: new Date(Date.now() - 1000),
      level: 'warning',
      message: 'Some annotations may need review',
    },
    {
      id: '4',
      timestamp: new Date(),
      level: 'info',
      message: 'Conversion in progress...',
    },
  ]);

  return <OperationLog entries={logs} maxHeight="200px" />;
}

function LiveProgressCardDemo() {
  const [progress, setProgress] = useState(35);
  const [logs, setLogs] = useState<LogEntry[]>([
    {
      id: '1',
      timestamp: new Date(),
      level: 'info',
      message: 'Starting dataset conversion',
    },
  ]);

  useEffect(() => {
    if (progress >= 100) return;
    const interval = setInterval(() => {
      setProgress((p) => {
        const next = p + Math.random() * 10;
        if (next >= 100) {
          setLogs((l) => [
            ...l,
            {
              id: Date.now().toString(),
              timestamp: new Date(),
              level: 'success',
              message: 'Conversion completed successfully!',
            },
          ]);
          return 100;
        }
        setLogs((l) => [
          ...l,
          {
            id: Date.now().toString(),
            timestamp: new Date(),
            level: 'info',
            message: `Processing... ${Math.round(next)}%`,
          },
        ]);
        return next;
      });
    }, 1500);
    return () => clearInterval(interval);
  }, [progress >= 100]);

  const steps: Step[] = [
    { id: '1', label: 'Upload' },
    { id: '2', label: 'Validate' },
    { id: '3', label: 'Convert' },
    { id: '4', label: 'Import' },
  ];

  return (
    <LiveProgressCard
      title="Dataset Conversion"
      steps={steps}
      currentStep={Math.floor((progress / 100) * steps.length)}
      logEntries={logs}
      progress={Math.round(progress)}
      status={progress >= 100 ? 'completed' : 'running'}
    />
  );
}

function RangeSliderDemo({ label = 'Sample Range' }: { label?: string }) {
  const [value, setValue] = useState<[number, number]>([25, 75]);

  return (
    <RangeSlider
      min={0}
      max={100}
      value={value}
      onChange={setValue}
      step={5}
      label={label}
      formatValue={(v) => `${v}%`}
    />
  );
}

function SelectFilterDemo() {
  const [format, setFormat] = useState<string | null>('yolo');
  const options = [
    { value: 'yolo', label: 'YOLO Format' },
    { value: 'coco', label: 'COCO Format' },
    { value: 'voc', label: 'Pascal VOC' },
  ];

  return (
    <div className="max-w-xs">
      <SelectFilter
        options={options}
        value={format}
        onChange={setFormat}
        label="Dataset Format"
        placeholder="Select format..."
      />
    </div>
  );
}
