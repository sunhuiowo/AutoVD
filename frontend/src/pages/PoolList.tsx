import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api, type Pool } from '../api/client';
import { Layers, RefreshCw, Trash2, Database, FolderArchive, Eye, SlidersHorizontal, X, Check } from 'lucide-react';
import { Button } from '../components/ui/Button';
import { PoolViewer } from './PoolViewer';
import { DedupConfigPanel, type DedupConfig } from '../components/dedup';

export function PoolList() {
  const [viewingPool, setViewingPool] = useState<string | null>(null);
  const [showFilterConfig, setShowFilterConfig] = useState(false);
  const [dedupConfig, setDedupConfig] = useState<DedupConfig>({
    methods: [
      { id: 'phash', enabled: true, params: { hamming_threshold: 10 } },
      { id: 'ahash', enabled: false, params: { threshold: 10 } },
      { id: 'dhash', enabled: false, params: { threshold: 10 } },
      { id: 'clip', enabled: false, params: { similarity_threshold: 0.95, model: 'clip_vit_b_32' } },
    ],
  });
  const queryClient = useQueryClient();

  const { data, isLoading, refetch, isFetching } = useQuery({
    queryKey: ['pools'],
    queryFn: () => api.listPools(),
  });

  const deleteMutation = useMutation({
    mutationFn: (name: string) => api.deletePool(name),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['pools'] }),
  });

  const pools = data?.data?.items ?? [];

  return (
    <>
      {viewingPool && (
        <PoolViewer poolName={viewingPool} onClose={() => setViewingPool(null)} />
      )}

      {/* Filter Config Modal */}
      {showFilterConfig && (
        <FilterConfigModal
          onClose={() => setShowFilterConfig(false)}
          dedupConfig={dedupConfig}
          onDedupConfigChange={setDedupConfig}
        />
      )}

      <div className="space-y-4">
        {/* Header */}
        <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
          <div>
            <h1 className="text-2xl font-bold text-white flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-primary/20 flex items-center justify-center">
                <Layers className="w-5 h-5 text-primary-light" />
              </div>
              类别池
            </h1>
            <p className="text-sm text-slate-400 mt-1">
              池名由数据集类别自动生成。转换后的YOLO数据保存在各池中。
            </p>
          </div>
          <Button
            variant="secondary"
            size="sm"
            leftIcon={<RefreshCw className={`w-4 h-4 ${isFetching ? 'animate-spin' : ''}`} />}
            onClick={() => refetch()}
          >
            刷新
          </Button>
          <Button
            variant="secondary"
            size="sm"
            leftIcon={<SlidersHorizontal className="w-4 h-4" />}
            onClick={() => setShowFilterConfig(true)}
          >
            过滤配置
          </Button>
        </div>

        {/* Pool Grid */}
        {isLoading ? (
          <div className="flex items-center justify-center py-12">
            <div className="animate-spin w-8 h-8 border-2 border-primary border-t-transparent rounded-full" />
          </div>
        ) : pools.length === 0 ? (
          <div className="glass rounded-xl p-12 text-center">
            <div className="w-16 h-16 rounded-2xl bg-surface mx-auto mb-4 flex items-center justify-center">
              <Layers className="w-8 h-8 text-slate-500" />
            </div>
            <h3 className="text-lg font-medium text-white mb-2">暂无类别池</h3>
            <p className="text-sm text-slate-400">上传数据集并转换后，将自动创建类别池</p>
            <p className="text-xs text-slate-500 mt-2">
              数据存储位置: <code className="text-primary-light">backend/data_pool/</code>
            </p>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {pools.map((pool) => (
              <PoolCard
                key={pool.name}
                pool={pool}
                onView={() => setViewingPool(pool.name)}
                onDelete={() => {
                  if (confirm(`确认删除池 "${pool.name}"？此操作不可恢复。`)) {
                    deleteMutation.mutate(pool.name);
                  }
                }}
                isDeleting={deleteMutation.isPending}
              />
            ))}
          </div>
        )}

        {/* Storage Info */}
        {pools.length > 0 && (
          <div className="glass rounded-xl p-4 mt-6">
            <div className="flex items-center gap-2 text-sm text-slate-400">
              <FolderArchive className="w-4 h-4" />
              <span>
                YOLO数据存储位置: <code className="text-primary-light">backend/data_pool/</code>
              </span>
            </div>
          </div>
        )}
      </div>
    </>
  );
}

interface PoolCardProps {
  pool: Pool;
  onView: () => void;
  onDelete: () => void;
  isDeleting: boolean;
}

function PoolCard({ pool, onView, onDelete, isDeleting }: PoolCardProps) {
  return (
    <div className="glass rounded-xl p-5 space-y-4 will-transform hover-lift cursor-pointer">
      {/* Header */}
      <div className="flex items-start justify-between">
        <div className="flex items-center gap-3">
          <div className="w-12 h-12 rounded-xl bg-gradient-to-br from-primary/30 to-primary/10 flex items-center justify-center">
            <Layers className="w-6 h-6 text-primary-light" />
          </div>
          <div>
            <h3 className="font-semibold text-white leading-tight tracking-tight">{pool.name}</h3>
            <p className="text-xs text-slate-500 mt-0.5">类别池</p>
          </div>
        </div>
      </div>

      {/* Classes */}
      {pool.classes?.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {pool.classes.map((cls: string) => (
            <span
              key={cls}
              className="text-xs px-2.5 py-1 rounded-full bg-primary/10 text-primary-light border border-primary/20"
            >
              {cls}
            </span>
          ))}
        </div>
      )}

      {/* Stats */}
      <div className="grid grid-cols-3 gap-3">
        <div className="bg-surface rounded-lg p-3 text-center">
          <div className="flex items-center justify-center gap-1.5 text-lg font-bold text-white">
            <Database className="w-4 h-4 text-accent" />
            {pool.image_count ?? 0}
          </div>
          <p className="text-xs text-slate-500 mt-1">图片数</p>
        </div>
        <div className="bg-surface rounded-lg p-3 text-center">
          <div className="text-lg font-bold text-white">{pool.dataset_count ?? pool.datasets?.length ?? 0}</div>
          <p className="text-xs text-slate-500 mt-1">数据集</p>
        </div>
        <div className="bg-surface rounded-lg p-3 text-center">
          <div className="text-lg font-bold text-white">{pool.class_count ?? pool.classes?.length ?? 0}</div>
          <p className="text-xs text-slate-500 mt-1">类别</p>
        </div>
      </div>

      {/* Dataset List */}
      {pool.datasets && pool.datasets.length > 0 && (
        <div className="mt-2">
          <p className="text-xs text-slate-500 mb-1">数据集列表：</p>
          <div className="flex flex-wrap gap-1.5">
            {pool.datasets.map((ds) => (
              <span
                key={ds.name}
                className="text-xs px-2 py-1 rounded-full bg-accent/10 text-accent border border-accent/20"
              >
                {ds.name} ({ds.image_count})
              </span>
            ))}
          </div>
        </div>
      )}

      {/* Created Date */}
      {pool.created_at && (
        <div className="text-xs text-slate-500">
          创建于: {new Date(pool.created_at).toLocaleString('zh-CN')}
        </div>
      )}

      {/* Actions */}
      <div className="flex items-center gap-2 pt-3 border-t border-white/5">
        <Button
          variant="primary"
          size="sm"
          leftIcon={<Eye className="w-3.5 h-3.5" />}
          onClick={onView}
        >
          查看图片
        </Button>
        <Button
          variant="ghost"
          size="sm"
          className="ml-auto text-red-400 hover:text-red-300 hover:bg-red-500/10"
          leftIcon={<Trash2 className="w-3.5 h-3.5" />}
          onClick={onDelete}
          isLoading={isDeleting}
        >
          删除
        </Button>
      </div>
    </div>
  );
}

interface FilterConfigModalProps {
  onClose: () => void;
  dedupConfig: DedupConfig;
  onDedupConfigChange: (config: DedupConfig) => void;
}

function FilterConfigModal({ onClose, dedupConfig, onDedupConfigChange }: FilterConfigModalProps) {
  const handleApply = () => {
    // TODO: Call API to save filter config
    console.log('Applying filter config:', dedupConfig);
    alert('过滤配置已保存（暂未实现后端 API）');
    onClose();
  };

  return (
    <div className="fixed inset-0 z-[70] bg-black/80 backdrop-blur-sm flex items-center justify-center p-4 animate-fade-in">
      <div className="glass-elevated rounded-2xl w-full max-w-lg max-h-[80vh] overflow-hidden flex flex-col">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-white/10">
          <h3 className="text-lg font-semibold text-white flex items-center gap-2">
            <SlidersHorizontal className="w-5 h-5 text-accent" />
            全局过滤配置
          </h3>
          <Button variant="ghost" size="sm" onClick={onClose}>
            <X className="w-5 h-5" />
          </Button>
        </div>

        {/* Content */}
        <div className="flex-1 overflow-auto p-6 space-y-6">
          <div>
            <p className="text-sm text-slate-400 mb-4">
              配置 Phase 2 过滤阶段使用的去重方法。这些设置将在运行过滤时生效。
            </p>
          </div>

          {/* Dedup Config Panel */}
          <DedupConfigPanel
            config={dedupConfig}
            onChange={onDedupConfigChange}
          />
        </div>

        {/* Footer */}
        <div className="flex items-center justify-end gap-3 px-6 py-4 border-t border-white/10">
          <Button variant="secondary" onClick={onClose}>
            取消
          </Button>
          <Button
            variant="primary"
            leftIcon={<Check className="w-4 h-4" />}
            onClick={handleApply}
          >
            应用到过滤
          </Button>
        </div>
      </div>
    </div>
  );
}
