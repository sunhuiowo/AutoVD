import { useState, useEffect } from 'react';
import { useQuery } from '@tanstack/react-query';
import { X, Loader2, Check } from 'lucide-react';
import { Button } from './Button';
import { RangeSlider } from './Filter';
import { DedupConfigPanel, type DedupConfig } from '../dedup';
import { api } from '../../api/client';

interface DatasetFilterModalProps {
  datasetName: string;
  poolName: string;
  currentImageCount: number;
  onClose: () => void;
  onSuccess: () => void;
}

export interface FilterConfig {
  minWidth: number;
  minHeight: number;
  blurThreshold: number;
  brightnessMin: number;
  brightnessMax: number;
  dedupEnabled: boolean;
  dedupConfig: DedupConfig;
}

const DEFAULT_FILTER_CONFIG: FilterConfig = {
  minWidth: 320,
  minHeight: 320,
  blurThreshold: 100,
  brightnessMin: 30,
  brightnessMax: 220,
  dedupEnabled: true,
  dedupConfig: {
    methods: [
      { id: 'phash', enabled: true, params: { hamming_threshold: 10 } },
      { id: 'ahash', enabled: false, params: { threshold: 10 } },
      { id: 'dhash', enabled: false, params: { threshold: 10 } },
      { id: 'clip', enabled: false, params: { similarity_threshold: 0.95, model: 'clip_vit_b_32' } },
    ],
  },
};

export function DatasetFilterModal({
  datasetName,
  poolName,
  currentImageCount,
  onClose,
  onSuccess,
}: DatasetFilterModalProps) {
  const [config, setConfig] = useState<FilterConfig>(DEFAULT_FILTER_CONFIG);
  const [isFiltering, setIsFiltering] = useState(false);
  const [taskId, setTaskId] = useState<string | null>(null);

  // Poll filter status
  const { data: statusData } = useQuery({
    queryKey: ['filter-status', taskId],
    queryFn: () => api.getFilterStatus(taskId!),
    enabled: !!taskId && isFiltering,
    refetchInterval: 500, // Poll every 500ms
  });

  // Watch for completion
  useEffect(() => {
    if (statusData?.data?.status === 'done') {
      setIsFiltering(false);
      setTimeout(() => {
        onSuccess();
        onClose();
      }, 1000);
    } else if (statusData?.data?.status === 'error') {
      setIsFiltering(false);
    }
  }, [statusData?.data?.status, onSuccess, onClose]);

  const updateConfig = <K extends keyof FilterConfig>(key: K, value: FilterConfig[K]) => {
    setConfig((prev) => ({ ...prev, [key]: value }));
  };

  const handleApply = async () => {
    setIsFiltering(true);
    try {
      const response = await api.filterDataset(poolName, datasetName, {
        min_width: config.minWidth,
        min_height: config.minHeight,
        blur_threshold: config.blurThreshold,
        brightness_min: config.brightnessMin,
        brightness_max: config.brightnessMax,
        dedup_enabled: config.dedupEnabled,
        dedup_config: config.dedupConfig,
      });
      setTaskId(response.data.task_id);
    } catch (error) {
      setIsFiltering(false);
      console.error('Filter failed:', error);
    }
  };

  const status = statusData?.data;
  const progress = status?.progress;
  const result = status?.result;

  // 计算进度百分比：running时用progress，done时用result
  const progressPercent = progress && progress.total > 0
    ? Math.round((progress.current / progress.total) * 100)
    : (result?.total_images && result?.passed_images
      ? Math.round((result.passed_images / result.total_images) * 100)
      : 0);

  return (
    <div className="fixed inset-0 z-[105] bg-black/80 backdrop-blur-sm flex items-center justify-center p-4 animate-fade-in">
      <div className="glass-elevated rounded-2xl w-full max-w-lg max-h-[85vh] overflow-hidden flex flex-col">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-[var(--border-subtle)]">
          <h3 className="text-lg font-semibold text-white flex items-center gap-2">
            <span className="w-5 h-5 rounded bg-primary/20 flex items-center justify-center text-primary-light text-sm">F</span>
            过滤数据集
          </h3>
          <Button variant="ghost" size="sm" onClick={onClose} disabled={isFiltering}>
            <X className="w-5 h-5" />
          </Button>
        </div>

        {/* Content */}
        <div className="flex-1 overflow-auto p-6 space-y-6">
          {/* Dataset Info */}
          <div className="p-3 rounded-lg bg-[var(--bg-tertiary)]">
            <div className="text-sm text-[var(--text-secondary)]">
              数据集: <span className="text-white font-medium">{datasetName}</span>
            </div>
            <div className="text-sm text-[var(--text-secondary)]">
              池: <span className="text-primary-light">{poolName}</span>
            </div>
            <div className="text-sm text-[var(--text-secondary)]">
              当前图片数: <span className="text-white font-medium">{currentImageCount}</span>
            </div>
          </div>

          {/* Progress Section - shown when filtering or done */}
          {isFiltering && status && (
            <div className="p-4 rounded-lg bg-[var(--bg-tertiary)] space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-sm text-white font-medium">
                  {status.message || '正在过滤...'}
                </span>
                <span className="text-sm text-primary-light">{progressPercent}%</span>
              </div>
              <div className="w-full h-2 bg-[var(--bg-secondary)] rounded-full overflow-hidden">
                <div
                  className="h-full bg-gradient-to-r from-primary to-primary-light transition-all duration-300"
                  style={{ width: `${progressPercent}%` }}
                />
              </div>
              <div className="flex justify-between text-xs text-[var(--text-muted)]">
                {progress ? (
                  <>
                    <span>{progress.current} / {progress.total}</span>
                    <span className="capitalize">{progress.phase?.replace('filter_', '') ?? ''}</span>
                  </>
                ) : result ? (
                  <>
                    <span>{result.passed_images} / {result.total_images} 通过</span>
                    <span>完成</span>
                  </>
                ) : (
                  <span>准备中...</span>
                )}
              </div>
            </div>
          )}

          {/* Quality Filter Section */}
          {!isFiltering && (
            <>
              <div className="space-y-4">
                <h4 className="text-sm font-medium text-slate-300">质量过滤</h4>

                <RangeSlider
                  label="最小分辨率"
                  min={64}
                  max={640}
                  step={32}
                  value={[config.minWidth, config.minHeight]}
                  onChange={([minWidth, minHeight]) => {
                    updateConfig('minWidth', minWidth);
                    updateConfig('minHeight', minHeight);
                  }}
                  formatValue={(v) => `${v}px`}
                />

                <RangeSlider
                  label="模糊度阈值"
                  min={10}
                  max={200}
                  step={10}
                  value={[config.blurThreshold, config.blurThreshold]}
                  onChange={([blurThreshold]) => updateConfig('blurThreshold', blurThreshold)}
                  formatValue={(v) => v.toString()}
                />

                <RangeSlider
                  label="亮度范围"
                  min={0}
                  max={255}
                  step={5}
                  value={[config.brightnessMin, config.brightnessMax]}
                  onChange={([brightnessMin, brightnessMax]) => {
                    updateConfig('brightnessMin', brightnessMin);
                    updateConfig('brightnessMax', brightnessMax);
                  }}
                  formatValue={(v) => v.toString()}
                />
              </div>

              {/* Dedup Section */}
              <div className="space-y-4">
                <h4 className="text-sm font-medium text-slate-300">去重</h4>
                <div className="p-3 rounded-lg bg-[var(--bg-tertiary)]">
                  <DedupConfigPanel
                    config={config.dedupConfig}
                    onChange={(dedupConfig) => updateConfig('dedupConfig', dedupConfig)}
                  />
                </div>
              </div>
            </>
          )}
        </div>

        {/* Footer */}
        <div className="flex items-center justify-end gap-3 px-6 py-4 border-t border-[var(--border-subtle)]">
          {isFiltering ? (
            <div className="flex items-center gap-2 text-[var(--text-secondary)]">
              <Loader2 className="w-4 h-4 animate-spin" />
              <span>过滤中...</span>
            </div>
          ) : status?.status === 'done' ? (
            <div className="flex items-center gap-2 text-accent">
              <Check className="w-4 h-4" />
              <span>完成</span>
            </div>
          ) : (
            <>
              <Button variant="secondary" onClick={onClose}>
                取消
              </Button>
              <Button variant="primary" onClick={handleApply}>
                开始过滤
              </Button>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
