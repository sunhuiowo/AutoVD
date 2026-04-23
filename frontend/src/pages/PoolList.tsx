import { useState, memo } from 'react';
import { useNavigate } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api, type Pool } from '../api/client';
import { Layers, Trash2, Database, FolderArchive, Eye, ChevronDown, ChevronUp } from 'lucide-react';
import { Button } from '../components/ui/Button';

export function PoolList() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const { data, isLoading } = useQuery({
    queryKey: ['pools'],
    queryFn: () => api.listPools(),
  });

  const deleteMutation = useMutation({
    mutationFn: (name: string) => api.deletePool(name),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['pools'] }),
  });

  const pools = data?.data?.items ?? [];

  return (
    <div className="relative w-full">
      <div className="space-y-4">
        {/* Header */}
        <div>
          <h1 className="text-2xl font-bold text-white flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-primary/20 flex items-center justify-center">
              <Layers className="w-5 h-5 text-primary-light" />
            </div>
            类别池
          </h1>
          <p className="text-sm text-[var(--text-secondary)] mt-1">
            池名由数据集类别自动生成。转换后的YOLO数据保存在各池中。
          </p>
        </div>

        {/* Pool Grid */}
        {isLoading ? (
          <div className="flex items-center justify-center py-12">
            <div className="animate-spin w-8 h-8 border-2 border-primary border-t-transparent rounded-full" />
          </div>
        ) : pools.length === 0 ? (
          <div className="card p-12 text-center">
            <div className="w-16 h-16 rounded-2xl bg-[var(--bg-tertiary)] mx-auto mb-4 flex items-center justify-center">
              <Layers className="w-8 h-8 text-[var(--text-muted)]" />
            </div>
            <h3 className="text-lg font-medium text-white mb-2">暂无类别池</h3>
            <p className="text-sm text-[var(--text-secondary)]">上传数据集并转换后，将自动创建类别池</p>
            <p className="text-xs text-[var(--text-muted)] mt-2">
              数据存储位置: <code className="text-[var(--primary-light)]">data_pool/</code>
            </p>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {pools.map((pool, index) => (
              <PoolCard
                key={pool.name}
                pool={pool}
                animationDelay={index * 50}
                onView={() => navigate(`/pools/${pool.name}`)}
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
          <div className="card p-4 mt-6">
            <div className="flex items-center gap-2 text-sm text-[var(--text-secondary)]">
              <FolderArchive className="w-4 h-4" />
              <span>
                YOLO数据存储位置: <code className="text-[var(--primary-light)]">data_pool/</code>
              </span>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

interface PoolCardProps {
  pool: Pool;
  onView: () => void;
  onDelete: () => void;
  isDeleting: boolean;
  animationDelay?: number;
}

const PoolCard = memo(function PoolCard({ pool, onView, onDelete, isDeleting, animationDelay = 0 }: PoolCardProps) {
  const [showDatasets, setShowDatasets] = useState(false);
  const [showClasses, setShowClasses] = useState(false);

  return (
    <div
      className="card p-5 space-y-4 group cursor-pointer"
      style={{
        animation: 'fade-up 0.4s var(--ease-out-expo) forwards',
        animationDelay: `${animationDelay}ms`,
        opacity: 0,
      }}
    >
      {/* Header */}
      <div className="flex items-start justify-between">
        <div className="flex items-center gap-3">
          <div className="w-12 h-12 rounded-xl bg-gradient-to-br from-[var(--primary)]/30 to-[var(--primary)]/10 flex items-center justify-center">
            <Layers className="w-6 h-6 text-[var(--primary-light)]" />
          </div>
          <div>
            <h3 className="font-semibold text-white leading-tight tracking-tight">{pool.name}</h3>
            <p className="text-xs text-[var(--text-muted)] mt-0.5">类别池</p>
          </div>
        </div>
      </div>

      {/* Classes - Collapsible */}
      {pool.classes && pool.classes.length > 0 && (
        <div>
          <button
            onClick={(e) => {
              e.stopPropagation();
              setShowClasses(!showClasses);
            }}
            className="flex items-center gap-2 text-xs text-[var(--text-secondary)] hover:text-[var(--text-primary)] transition-colors"
          >
            <span>类别 ({pool.classes.length})</span>
            {showClasses ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
          </button>
          {showClasses && (
            <div className="mt-2 flex flex-wrap gap-1.5 animate-fade-in">
              {pool.classes.map((cls: string) => (
                <span
                  key={cls}
                  className="badge badge-primary"
                >
                  {cls}
                </span>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Stats */}
      <div className="grid grid-cols-3 gap-3">
        <div className="bg-[var(--bg-tertiary)] rounded-lg p-3 text-center">
          <div className="flex items-center justify-center gap-1.5 text-lg font-bold text-white">
            <Database className="w-4 h-4 text-[var(--accent)]" />
            {pool.image_count ?? 0}
          </div>
          <p className="text-xs text-[var(--text-muted)] mt-1">图片数</p>
        </div>
        <div className="bg-[var(--bg-tertiary)] rounded-lg p-3 text-center">
          <div className="text-lg font-bold text-white">{pool.dataset_count ?? pool.datasets?.length ?? 0}</div>
          <p className="text-xs text-[var(--text-muted)] mt-1">数据集</p>
        </div>
        <div className="bg-[var(--bg-tertiary)] rounded-lg p-3 text-center">
          <div className="text-lg font-bold text-white">{pool.class_count ?? pool.classes?.length ?? 0}</div>
          <p className="text-xs text-[var(--text-muted)] mt-1">类别</p>
        </div>
      </div>

      {/* Dataset List - Collapsible */}
      {pool.datasets && pool.datasets.length > 0 && (
        <div className="mt-2">
          <button
            onClick={(e) => {
              e.stopPropagation();
              setShowDatasets(!showDatasets);
            }}
            className="flex items-center gap-2 text-xs text-[var(--text-secondary)] hover:text-[var(--text-primary)] transition-colors"
          >
            <span>数据集列表 ({pool.datasets.length})</span>
            {showDatasets ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
          </button>
          {showDatasets && (
            <div className="mt-2 flex flex-wrap gap-1.5 animate-fade-in">
              {pool.datasets.map((ds) => (
                <span
                  key={ds.name}
                  className="badge badge-accent"
                >
                  {ds.name} ({ds.image_count})
                </span>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Created Date */}
      {pool.created_at && (
        <div className="text-xs text-[var(--text-muted)]">
          创建于: {new Date(pool.created_at).toLocaleString('zh-CN')}
        </div>
      )}

      {/* Actions */}
      <div className="flex items-center gap-2 pt-3 border-t border-[var(--border-subtle)]">
        <Button
          variant="primary"
          size="sm"
          leftIcon={<Eye className="w-3.5 h-3.5" />}
          onClick={onView}
        >
          详情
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
});
