import { DedupMethodCard } from './DedupMethodCard';
import { DedupSliderParam } from './DedupSliderParam';
import { SelectFilter } from '../ui/Filter';

export interface DedupMethod {
  id: 'phash' | 'ahash' | 'dhash' | 'clip';
  enabled: boolean;
  params: Record<string, any>;
}

export interface DedupConfig {
  methods: DedupMethod[];
}

interface DedupConfigPanelProps {
  config: DedupConfig;
  onChange: (config: DedupConfig) => void;
}

const METHOD_INFO = {
  phash: { name: 'pHash', description: '基于 DCT 变换的感知哈希' },
  ahash: { name: 'AHash', description: '基于均值化的感知哈希' },
  dhash: { name: 'DHash', description: '基于梯度方向的感知哈希' },
  clip: { name: 'Clip Embedding', description: '使用 AI 判断语义相似度' },
};

export function DedupConfigPanel({ config, onChange }: DedupConfigPanelProps) {
  const updateMethod = (id: string, updates: Partial<DedupMethod>) => {
    const newMethods = config.methods.map((m) =>
      m.id === id ? { ...m, ...updates } : m
    );
    onChange({ ...config, methods: newMethods });
  };

  return (
    <div className="space-y-3">
      <h4 className="text-sm font-medium text-slate-300">去重方法配置</h4>
      <p className="text-xs text-slate-500">
        启用多个方法时，使用交集策略：只有所有方法都认为重复才移除
      </p>

      {config.methods.map((method) => {
        const info = METHOD_INFO[method.id];
        if (!info) return null;

        return (
          <DedupMethodCard
            key={method.id}
            id={method.id}
            name={info.name}
            description={info.description}
            enabled={method.enabled}
            onToggle={(enabled) => updateMethod(method.id, { enabled })}
            defaultExpanded={method.enabled}
            params={
              <div className="space-y-4">
                {method.id === 'phash' && (
                  <DedupSliderParam
                    label="Hamming 距离阈值"
                    value={method.params.hamming_threshold ?? 10}
                    onChange={(v) =>
                      updateMethod(method.id, {
                        params: { ...method.params, hamming_threshold: v },
                      })
                    }
                    min={1}
                    max={20}
                  />
                )}

                {(method.id === 'ahash' || method.id === 'dhash') && (
                  <DedupSliderParam
                    label="阈值"
                    value={method.params.threshold ?? 10}
                    onChange={(v) =>
                      updateMethod(method.id, {
                        params: { ...method.params, threshold: v },
                      })
                    }
                    min={1}
                    max={20}
                  />
                )}

                {method.id === 'clip' && (
                  <>
                    <DedupSliderParam
                      label="相似度阈值"
                      value={method.params.similarity_threshold ?? 0.95}
                      onChange={(v) =>
                        updateMethod(method.id, {
                          params: { ...method.params, similarity_threshold: v },
                        })
                      }
                      min={0.5}
                      max={1.0}
                      step={0.01}
                      formatValue={(v) => v.toFixed(2)}
                    />
                    <SelectFilter
                      label="CLIP 模型"
                      value={method.params.model || 'clip_vit_b_32'}
                      onChange={(v) =>
                        updateMethod(method.id, {
                          params: { ...method.params, model: v },
                        })
                      }
                      options={[
                        { value: 'clip_vit_b_32', label: 'ViT-B/32 (轻量快速)' },
                        { value: 'clip_vit_b_16', label: 'ViT-B/16 (平衡)' },
                        { value: 'clip_vit_l_14', label: 'ViT-L/14 (高精度)' },
                      ]}
                    />
                  </>
                )}
              </div>
            }
          />
        );
      })}
    </div>
  );
}