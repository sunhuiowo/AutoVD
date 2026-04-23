import { useState, memo, useCallback, useMemo } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api, type PoolImage, type Pool, type MergeResult, type MergedDataset } from '../api/client';
import { Button } from '../components/ui/Button';
import { useToast } from '../components/ui/Toast';
import { ArrowLeft, ZoomIn, Eye, X, ChevronLeft, ChevronRight, GitMerge, Check, Loader2, Download, Trash2, FolderOpen, Database } from 'lucide-react';
import { DedupConfigPanel } from '../components/dedup';
import type { DedupConfig } from '../components/dedup';

type TabType = 'source' | 'datasets' | 'merged';

export function PoolViewer() {
  const { name } = useParams<{ name: string }>();
  const navigate = useNavigate();
  const poolName = name || '';

  const [page, setPage] = useState(0);
  const [pageInput, setPageInput] = useState('');
  const [activeTab, setActiveTab] = useState<TabType>('source');
  const [showMergeModal, setShowMergeModal] = useState(false);
  const pageSize = 12;
  const queryClient = useQueryClient();

  const { data, isLoading } = useQuery({
    queryKey: ['pool-images', poolName, page],
    queryFn: () => api.getPoolImages(poolName, page * pageSize, pageSize),
    staleTime: 30000,
  });

  const poolQuery = useQuery({
    queryKey: ['pool', poolName],
    queryFn: () => api.getPool(poolName),
  });

  const mergedQuery = useQuery({
    queryKey: ['pool-merged', poolName],
    queryFn: () => api.getPoolMerged(poolName),
    staleTime: 10000,
  });

  const images = data?.data?.items ?? [];
  const total = data?.data?.total ?? 0;
  const totalPages = Math.ceil(total / pageSize);
  const pool = poolQuery.data?.data;
  const mergedDatasets = mergedQuery.data?.data?.items ?? [];

  // Normalize pool.datasets to always be an array
  // Only show filtered datasets in pool - skip unified (unfiltered) ones
  const normalizedDatasets = useMemo(() => {
    if (!pool?.datasets) return [];
    if (Array.isArray(pool.datasets)) return pool.datasets;
    return Object.entries(pool.datasets)
      .filter(([name, info]: [string, any]) => info.status === 'filtered' || info.filtered_count != null)
      .map(([name, info]: [string, any]) => ({
        name,
        image_count: info.filtered_count ?? 0,
        status: info.status,
        filtered_count: info.filtered_count,
      }));
  }, [pool?.datasets]);

return (
    <div className="relative z-[100] w-full max-w-[1600px] mx-auto bg-[var(--bg-primary)] flex flex-col animate-fade-in">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-[var(--border-subtle)]">
          <div className="flex items-center gap-4">
            <Button variant="ghost" size="sm" onClick={() => navigate('/pools')}>
              <ArrowLeft className="w-5 h-5" />
            </Button>
            <div>
              <h2 className="text-lg font-semibold text-white">
                池详情: <span className="text-[var(--primary-light)]">{poolName}</span>
              </h2>
              {pool && (
                <p className="text-sm text-[var(--text-secondary)]">
                  {pool.classes?.join(', ')}
                </p>
              )}
            </div>
          </div>
          <div className="flex items-center gap-2">
            <Button
              variant="secondary"
              size="sm"
              leftIcon={<GitMerge className="w-4 h-4" />}
              onClick={() => setShowMergeModal(true)}
            >
              合并数据集
            </Button>
            <Button variant="ghost" size="sm" onClick={() => navigate('/pools')}>
              <X className="w-5 h-5" />
            </Button>
          </div>
        </div>

        {/* Tabs */}
        <div className="flex border-b border-[var(--border-subtle)] bg-[var(--bg-secondary)]/50">
          <button
            className={`px-6 py-3 text-sm font-medium transition-all ${
              activeTab === 'source'
                ? 'text-white border-b-2 border-[var(--primary)]'
                : 'text-[var(--text-secondary)] hover:text-[var(--text-primary)]'
            }`}
            onClick={() => setActiveTab('source')}
          >
            图片 ({total})
          </button>
          <button
            className={`px-6 py-3 text-sm font-medium transition-all ${
              activeTab === 'datasets'
                ? 'text-white border-b-2 border-[var(--primary)]'
                : 'text-[var(--text-secondary)] hover:text-[var(--text-primary)]'
            }`}
            onClick={() => setActiveTab('datasets')}
          >
            数据集 ({normalizedDatasets.length})
          </button>
          <button
            className={`px-6 py-3 text-sm font-medium transition-all ${
              activeTab === 'merged'
                ? 'text-white border-b-2 border-[var(--accent)]'
                : 'text-[var(--text-secondary)] hover:text-[var(--text-primary)]'
            }`}
            onClick={() => setActiveTab('merged')}
          >
            已合并 ({mergedDatasets.length})
          </button>
        </div>

        {/* Content */}
        <div className="flex-1 overflow-auto p-6">
          {activeTab === 'source' ? (
          isLoading ? (
            <div className="flex items-center justify-center h-64">
              <div className="animate-spin w-8 h-8 border-2 border-primary border-t-transparent rounded-full" />
            </div>
          ) : images.length === 0 ? (
            <div className="flex flex-col items-center justify-center h-64 text-[var(--text-secondary)]">
              <Eye className="w-12 h-12 mb-4 opacity-50" />
              <p>暂无图片</p>
            </div>
          ) : (
            <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4">
              {images.map((img) => (
                <ImageCard key={img.image_name} image={img} />
              ))}
            </div>
          )
        ) : activeTab === 'datasets' ? (
          <DatasetListInPool poolName={poolName} datasets={normalizedDatasets} />
        ) : (
          <MergedDatasetList poolName={poolName} datasets={mergedDatasets} />
        )}
      </div>

      {/* Pagination */}
      {activeTab === 'source' && totalPages > 1 && (
        <div className="flex items-center justify-center gap-4 py-4 border-t border-[var(--border-subtle)]">
          <Button
            variant="secondary"
            size="sm"
            disabled={page === 0}
            onClick={() => setPage((p) => Math.max(0, p - 1))}
          >
            <ChevronLeft className="w-4 h-4" />
          </Button>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              const pageNum = parseInt(pageInput);
              if (pageNum >= 1 && pageNum <= totalPages) {
                setPage(pageNum - 1);
              }
              setPageInput('');
            }}
            className="flex items-center gap-2"
          >
            <input
              type="number"
              min="1"
              max={totalPages}
              value={pageInput}
              onChange={(e) => setPageInput(e.target.value)}
              placeholder={`1-${totalPages}`}
              className="input w-20 text-center text-sm"
            />
            <Button type="submit" variant="secondary" size="sm">
              跳转
            </Button>
          </form>

          <span className="text-sm text-[var(--text-secondary)]">
            第 {page + 1} / {totalPages} 页
          </span>

          <Button
            variant="secondary"
            size="sm"
            disabled={page >= totalPages - 1}
            onClick={() => setPage((p) => Math.min(totalPages - 1, p + 1))}
          >
            <ChevronRight className="w-4 h-4" />
          </Button>
        </div>
      )}

      {/* Merge Modal */}
      {showMergeModal && pool && (
        <MergeModal
          pool={pool}
          poolName={poolName}
          onClose={() => setShowMergeModal(false)}
          onSuccess={() => {
            setShowMergeModal(false);
            queryClient.invalidateQueries({ queryKey: ['pool', poolName] });
          }}
        />
      )}
    </div>
  );
}

interface MergeModalProps {
  pool: Pool;
  poolName: string;
  onClose: () => void;
  onSuccess: (result: MergeResult) => void;
}

function MergeModal({ pool, poolName, onClose, onSuccess }: MergeModalProps) {
  const toast = useToast();
  const [selectedDatasets, setSelectedDatasets] = useState<string[]>([]);
  const [mergedName, setMergedName] = useState(poolName + '-merged');
  const [dedup, setDedup] = useState(true);
  const [dedupConfig, setDedupConfig] = useState<DedupConfig>({
    methods: [
      { id: 'phash', enabled: true, params: { hamming_threshold: 10 } },
      { id: 'ahash', enabled: false, params: { threshold: 10 } },
      { id: 'dhash', enabled: false, params: { threshold: 10 } },
      { id: 'clip', enabled: false, params: { similarity_threshold: 0.95, model: 'clip_vit_b_32' } },
    ],
  });
  const [trainRatio, setTrainRatio] = useState(0.7);
  const [valRatio, setValRatio] = useState(0.2);

  const mergeMutation = useMutation({
    mutationFn: () => api.mergePoolDatasets(poolName, {
      dataset_names: selectedDatasets,
      merged_name: mergedName,
      dedup,
      train_ratio: trainRatio,
      val_ratio: valRatio,
      test_ratio: 1 - trainRatio - valRatio,
      dedup_config: dedupConfig,
    }),
    onSuccess: (result) => {
      onSuccess(result.data);
    },
  });

  // Get datasets from pool - only show filtered datasets for merge
  const datasets = useMemo(() => {
    if (!pool.datasets) return [];
    if (Array.isArray(pool.datasets)) return pool.datasets;
    return Object.entries(pool.datasets)
      .filter(([name, info]: [string, any]) => info.status === 'filtered' || info.filtered_count != null)
      .map(([name, info]: [string, any]) => ({
        name,
        image_count: info.filtered_count ?? 0,
        status: info.status,
      }));
  }, [pool.datasets]);

  const toggleDataset = (name: string) => {
    setSelectedDatasets(prev =>
      prev.includes(name)
        ? prev.filter(n => n !== name)
        : [...prev, name]
    );
  };

  const handleMerge = () => {
    if (selectedDatasets.length < 2) {
      toast.warning('请至少选择2个数据集进行合并');
      return;
    }
    mergeMutation.mutate();
  };

  return (
    <div className="fixed inset-0 z-[105] bg-black/80 backdrop-blur-sm flex items-center justify-center p-4 animate-fade-in">
      <div className="glass-elevated rounded-2xl w-full max-w-lg max-h-[80vh] overflow-hidden flex flex-col">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-[var(--border-subtle)]">
          <h3 className="text-lg font-semibold text-white flex items-center gap-2">
            <GitMerge className="w-5 h-5 text-[var(--primary-light)]" />
            合并数据集
          </h3>
          <Button variant="ghost" size="sm" onClick={onClose}>
            <X className="w-5 h-5" />
          </Button>
        </div>

        {/* Content */}
        <div className="flex-1 overflow-auto p-6 space-y-6">
          {/* Dataset Selection */}
          <div>
            <label className="block text-sm font-medium text-[var(--text-secondary)] mb-3">
              选择要合并的数据集（至少2个）
            </label>
            <div className="space-y-2">
              {datasets.map((ds) => {
                const dsName = typeof ds === 'string' ? ds : ds.name;
                const dsCount = typeof ds === 'string' ? 0 : (ds.image_count || 0);
                const isSelected = selectedDatasets.includes(dsName);

                return (
                  <div
                    key={dsName}
                    className={`flex items-center gap-3 p-3 rounded-lg border cursor-pointer transition-all ${
                      isSelected
                        ? 'bg-[var(--primary)]/10 border-[var(--primary)]/50'
                        : 'bg-[var(--bg-tertiary)] border-[var(--border-subtle)] hover:border-[var(--border-hover)]'
                    }`}
                    onClick={() => toggleDataset(dsName)}
                  >
                    <div className={`w-5 h-5 rounded border-2 flex items-center justify-center transition-all ${
                      isSelected
                        ? 'bg-[var(--primary)] border-[var(--primary)]'
                        : 'border-[var(--text-muted)]'
                    }`}>
                      {isSelected && <Check className="w-3 h-3 text-white" />}
                    </div>
                    <span className="text-white font-medium">{dsName}</span>
                    {dsCount > 0 && (
                      <span className="text-xs text-[var(--text-secondary)] ml-auto">{dsCount} 张图片</span>
                    )}
                  </div>
                );
              })}
            </div>
            {datasets.length === 0 && (
              <p className="text-[var(--text-muted)] text-sm">该池暂无数据集</p>
            )}
          </div>

          {/* Merged Name */}
          <div>
            <label className="block text-sm font-medium text-[var(--text-secondary)] mb-2">
              合并后的名称
            </label>
            <input
              type="text"
              value={mergedName}
              onChange={(e) => setMergedName(e.target.value)}
              className="input w-full"
              placeholder="输入合并后的名称"
            />
          </div>

          {/* Dedup Option */}
          <div className="flex items-center gap-3">
            <div
              className={`w-5 h-5 rounded border-2 flex items-center justify-center cursor-pointer transition-all ${
                dedup
                  ? 'bg-[var(--accent)] border-[var(--accent)]'
                  : 'border-[var(--text-muted)]'
              }`}
              onClick={() => setDedup(!dedup)}
            >
              {dedup && <Check className="w-3 h-3 text-white" />}
            </div>
            <div>
              <span className="text-white font-medium">启用去重</span>
              <p className="text-xs text-[var(--text-secondary)]">自动去除相似/重复图片</p>
            </div>
          </div>

          {/* Dedup Config Panel */}
          {dedup && (
            <DedupConfigPanel
              config={dedupConfig}
              onChange={setDedupConfig}
            />
          )}

          {/* Split Ratios */}
          <div>
            <label className="block text-sm font-medium text-[var(--text-secondary)] mb-2">
              数据集划分比例
            </label>
            <div className="grid grid-cols-3 gap-3">
              <div>
                <label className="text-xs text-[var(--text-muted)] mb-1 block">训练集</label>
                <input
                  type="number"
                  min="0"
                  max="1"
                  step="0.05"
                  value={trainRatio}
                  onChange={(e) => setTrainRatio(parseFloat(e.target.value) || 0)}
                  className="input w-full text-center"
                />
              </div>
              <div>
                <label className="text-xs text-[var(--text-muted)] mb-1 block">验证集</label>
                <input
                  type="number"
                  min="0"
                  max="1"
                  step="0.05"
                  value={valRatio}
                  onChange={(e) => setValRatio(parseFloat(e.target.value) || 0)}
                  className="input w-full text-center"
                />
              </div>
              <div>
                <label className="text-xs text-[var(--text-muted)] mb-1 block">测试集</label>
                <input
                  type="number"
                  min="0"
                  max="1"
                  step="0.05"
                  value={1 - trainRatio - valRatio}
                  disabled
                  className="input w-full text-center bg-[var(--bg-tertiary)]/50"
                />
              </div>
            </div>
          </div>
        </div>

        {/* Footer */}
        <div className="flex items-center justify-end gap-3 px-6 py-4 border-t border-[var(--border-subtle)]">
          <Button variant="secondary" onClick={onClose}>
            取消
          </Button>
          <Button
            variant="primary"
            leftIcon={mergeMutation.isPending ? <Loader2 className="w-4 h-4 animate-spin" /> : <GitMerge className="w-4 h-4" />}
            onClick={handleMerge}
            disabled={selectedDatasets.length < 2 || mergeMutation.isPending}
            isLoading={mergeMutation.isPending}
          >
            {mergeMutation.isPending ? '合并中...' : '开始合并'}
          </Button>
        </div>

        {/* Error */}
        {mergeMutation.isError && (
          <div className="px-6 py-3 bg-red-500/10 border-t border-red-500/20">
            <p className="text-sm text-red-400">合并失败: {(mergeMutation.error as Error)?.message || '未知错误'}</p>
          </div>
        )}
      </div>
    </div>
  );
}

// Dataset List in Pool Component
interface DatasetListInPoolProps {
  poolName: string;
  datasets: { name: string; image_count?: number }[];
}

function DatasetListInPool({ poolName, datasets }: DatasetListInPoolProps) {
  const queryClient = useQueryClient();
  const toast = useToast();

  const deleteMutation = useMutation({
    mutationFn: (datasetName: string) => api.deletePoolDataset(poolName, datasetName),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['pool', poolName] });
      queryClient.invalidateQueries({ queryKey: ['pools'] });
      toast.success('数据集已删除');
    },
    onError: (error: any) => {
      toast.error(`删除失败: ${error?.response?.data?.detail || error.message}`);
    },
  });

  if (!datasets || datasets.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center h-64 text-[var(--text-secondary)]">
        <Database className="w-12 h-12 mb-4 opacity-50" />
        <p>该池暂无数据集</p>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {datasets.map((ds) => (
        <div key={ds.name} className="card p-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-lg bg-[var(--primary)]/20 flex items-center justify-center">
              <Database className="w-5 h-5 text-[var(--primary-light)]" />
            </div>
            <div>
              <h4 className="font-medium text-white">{ds.name}</h4>
              <p className="text-xs text-[var(--text-secondary)]">{ds.image_count || 0} 张图片</p>
            </div>
          </div>
          <Button
            variant="ghost"
            size="sm"
            className="text-red-400 hover:text-red-300 hover:bg-red-500/10"
            leftIcon={<Trash2 className="w-4 h-4" />}
            onClick={() => {
              if (confirm(`确认删除数据集 "${ds.name}"？此操作不可恢复。`)) {
                deleteMutation.mutate(ds.name);
              }
            }}
            isLoading={deleteMutation.isPending}
          >
            删除
          </Button>
        </div>
      ))}
    </div>
  );
}

// Merged Dataset List Component
interface MergedDatasetListProps {
  poolName: string;
  datasets: MergedDataset[];
}

function MergedDatasetList({ poolName, datasets }: MergedDatasetListProps) {
  const queryClient = useQueryClient();
  const [viewingMerged, setViewingMerged] = useState<string | null>(null);

  const deleteMutation = useMutation({
    mutationFn: (mergedName: string) => api.deletePoolMerged(poolName, mergedName),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['pool-merged', poolName] });
    },
  });

  const handleExport = (merged: MergedDataset) => {
    const downloadUrl = api.downloadMergedDataset(poolName, merged.name);
    window.open(downloadUrl, '_blank');
  };

  if (datasets.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center h-64 text-[var(--text-secondary)]">
        <FolderOpen className="w-12 h-12 mb-4 opacity-50" />
        <p>暂无合并数据集</p>
        <p className="text-xs mt-2">选择多个源数据集后点击"合并数据集"</p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {datasets.map((merged) => (
        <div key={merged.name} className="card p-5 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-[var(--accent)]/30 to-[var(--accent)]/10 flex items-center justify-center">
                <GitMerge className="w-5 h-5 text-[var(--accent)]" />
              </div>
              <div>
                <h3 className="font-semibold text-white">{merged.name}</h3>
                <p className="text-xs text-[var(--text-muted)]">
                  {new Date(merged.created_at).toLocaleString('zh-CN')}
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <Button
                variant="secondary"
                size="sm"
                leftIcon={<Eye className="w-4 h-4" />}
                onClick={() => setViewingMerged(merged.name)}
              >
                查看
              </Button>
              <Button
                variant="ghost"
                size="sm"
                leftIcon={<Download className="w-4 h-4" />}
                onClick={() => handleExport(merged)}
              >
                导出
              </Button>
              <Button
                variant="ghost"
                size="sm"
                className="text-red-400 hover:text-red-300 hover:bg-red-500/10"
                leftIcon={<Trash2 className="w-4 h-4" />}
                onClick={() => {
                  if (confirm(`确认删除 "${merged.name}"？`)) {
                    deleteMutation.mutate(merged.name);
                  }
                }}
                isLoading={deleteMutation.isPending}
              />
            </div>
          </div>

          <div className="grid grid-cols-4 gap-3">
            <div className="bg-[var(--bg-tertiary)] rounded-lg p-3 text-center">
              <div className="text-lg font-bold text-white">{merged.total_images}</div>
              <p className="text-xs text-[var(--text-muted)]">原始图片</p>
            </div>
            <div className="bg-[var(--bg-tertiary)] rounded-lg p-3 text-center">
              <div className="text-lg font-bold text-[var(--accent)]">{merged.after_dedup || merged.total_images}</div>
              <p className="text-xs text-[var(--text-muted)]">去重后</p>
            </div>
            {(merged.duplicates_removed ?? 0) > 0 && (
              <div className="bg-[var(--bg-tertiary)] rounded-lg p-3 text-center">
                <div className="text-lg font-bold text-[var(--warning)]">-{merged.duplicates_removed}</div>
                <p className="text-xs text-[var(--text-muted)]">已去重</p>
              </div>
            )}
            <div className="bg-[var(--bg-tertiary)] rounded-lg p-3 text-center">
              <div className="text-lg font-bold text-white">
                {merged.splits?.train || 0} / {merged.splits?.val || 0} / {merged.splits?.test || 0}
              </div>
              <p className="text-xs text-[var(--text-muted)]">train/val/test</p>
            </div>
          </div>

          {merged.source_datasets && merged.source_datasets.length > 0 && (
            <div className="flex flex-wrap gap-2">
              <span className="text-xs text-[var(--text-muted)]">来源：</span>
              {merged.source_datasets.map((ds) => (
                <span key={ds} className="badge badge-primary">
                  {ds}
                </span>
              ))}
            </div>
          )}
        </div>
      ))}

      {viewingMerged && (
        <MergedViewerModal
          poolName={poolName}
          mergedName={viewingMerged}
          onClose={() => setViewingMerged(null)}
        />
      )}
    </div>
  );
}

interface MergedViewerModalProps {
  poolName: string;
  mergedName: string;
  onClose: () => void;
}

function MergedViewerModal({ poolName, mergedName, onClose }: MergedViewerModalProps) {
  const [page, setPage] = useState(0);
  const [pageInput, setPageInput] = useState('');
  const pageSize = 12;

  const { data, isLoading } = useQuery({
    queryKey: ['merged-images', poolName, mergedName, page],
    queryFn: () => api.getMergedImages(poolName, mergedName, page * pageSize, pageSize),
    staleTime: 10000,
  });

  const images = data?.data?.items ?? [];
  const total = data?.data?.total ?? 0;
  const totalPages = Math.ceil(total / pageSize);

  return (
    <div className="fixed inset-0 z-[110] bg-black/95 backdrop-blur-xl flex flex-col animate-fade-in">
      <div className="flex items-center justify-between px-4 py-3 border-b border-[var(--border-subtle)] bg-[var(--bg-secondary)]/80">
        <div className="flex items-center gap-4">
          <Button variant="ghost" size="sm" onClick={onClose}>
            <ArrowLeft className="w-4 h-4 mr-2" />
            返回
          </Button>
          <div>
            <h2 className="text-lg font-semibold text-white">
              合并数据集: <span className="text-[var(--accent)]">{mergedName}</span>
            </h2>
            <p className="text-sm text-[var(--text-secondary)]">{total} 张图片</p>
          </div>
        </div>
        <Button variant="ghost" size="sm" onClick={onClose}>
          <X className="w-5 h-5" />
        </Button>
      </div>

      <div className="flex-1 overflow-auto p-4">
        {isLoading ? (
          <div className="flex items-center justify-center h-64">
            <div className="animate-spin w-8 h-8 border-2 border-[var(--primary)] border-t-transparent rounded-full" />
          </div>
        ) : images.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-64 text-[var(--text-secondary)]">
            <FolderOpen className="w-12 h-12 mb-4 opacity-50" />
            <p>暂无图片</p>
          </div>
        ) : (
          <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4">
            {images.map((img) => (
              <MergedImageCard key={img.image_name} image={img} />
            ))}
          </div>
        )}
      </div>

      {totalPages > 1 && (
        <div className="flex items-center justify-center gap-4 py-4 border-t border-[var(--border-subtle)]">
          <Button
            variant="secondary"
            size="sm"
            disabled={page === 0}
            onClick={() => setPage((p) => Math.max(0, p - 1))}
          >
            <ChevronLeft className="w-4 h-4" />
          </Button>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              const pageNum = parseInt(pageInput);
              if (pageNum >= 1 && pageNum <= totalPages) {
                setPage(pageNum - 1);
              }
              setPageInput('');
            }}
            className="flex items-center gap-2"
          >
            <input
              type="number"
              min="1"
              max={totalPages}
              value={pageInput}
              onChange={(e) => setPageInput(e.target.value)}
              placeholder={`1-${totalPages}`}
              className="input w-20 text-center text-sm"
            />
            <Button type="submit" variant="secondary" size="sm">
              跳转
            </Button>
          </form>

          <span className="text-sm text-[var(--text-secondary)]">
            第 {page + 1} / {totalPages} 页
          </span>

          <Button
            variant="secondary"
            size="sm"
            disabled={page >= totalPages - 1}
            onClick={() => setPage((p) => Math.min(totalPages - 1, p + 1))}
          >
            <ChevronRight className="w-4 h-4" />
          </Button>
        </div>
      )}
    </div>
  );
}

// Image card for merged datasets
interface MergedImageCardProps {
  image: PoolImage;
}

const MergedImageCard = memo(function MergedImageCard({ image }: MergedImageCardProps) {
  const [showModal, setShowModal] = useState(false);

  // Convert pool_path to URL path
  const imageUrl = image.image_path.replace(/.*?data_pool\//, '/pool-images/');

  return (
    <>
      <div
        className="relative group card overflow-hidden cursor-pointer"
        onClick={() => setShowModal(true)}
      >
        <div className="aspect-[4/3] bg-[var(--bg-tertiary)] relative overflow-hidden">
          <img
            src={imageUrl}
            alt={image.image_name}
            className="absolute inset-0 w-full h-full object-cover transition-transform duration-300 group-hover:scale-105"
            loading="lazy"
          />
        </div>
        <div className="absolute inset-0 bg-gradient-to-t from-black/80 via-black/20 to-transparent opacity-0 group-hover:opacity-100 transition-all duration-200" />
        <div className="absolute bottom-0 left-0 right-0 p-3 opacity-0 group-hover:opacity-100 transition-all duration-200 translate-y-1 group-hover:translate-y-0">
          <p className="text-xs text-white/90 truncate font-medium">{image.image_name}</p>
          <p className="text-xs text-white/60">{image.bboxes.length} 个标注</p>
        </div>
        <div className="absolute top-2 right-2 opacity-0 group-hover:opacity-100 transition-all duration-200 scale-75 group-hover:scale-100">
          <ZoomIn className="w-5 h-5 text-white drop-shadow-lg" />
        </div>
      </div>

      {showModal && (
        <ImageModal image={image} onClose={() => setShowModal(false)} />
      )}
    </>
  );
});

interface ImageCardProps {
  image: PoolImage;
}

const ImageCard = memo(function ImageCard({ image }: ImageCardProps) {
  const [showModal, setShowModal] = useState(false);
  const openModal = useCallback(() => setShowModal(true), []);
  const closeModal = useCallback(() => setShowModal(false), []);

  // Convert pool_path to URL path
  const imageUrl = image.image_path.replace(/.*?data_pool\//, '/pool-images/');

  return (
    <>
      <div
        className="relative group card overflow-hidden cursor-pointer"
        onClick={openModal}
      >
        {/* Aspect ratio placeholder */}
        <div className="aspect-[4/3] bg-[var(--bg-tertiary)] relative overflow-hidden">
          <img
            src={imageUrl}
            alt={image.image_name}
            className="absolute inset-0 w-full h-full object-cover transition-transform duration-300 group-hover:scale-105"
            loading="lazy"
          />
          {/* Loading skeleton */}
          <div className="absolute inset-0 skeleton opacity-0 transition-opacity duration-300 [&amp;:not([src])]:opacity-100" />
        </div>
        <div className="absolute inset-0 bg-gradient-to-t from-black/80 via-black/20 to-transparent opacity-0 group-hover:opacity-100 transition-all duration-200" />
        <div className="absolute bottom-0 left-0 right-0 p-3 opacity-0 group-hover:opacity-100 transition-all duration-200 translate-y-1 group-hover:translate-y-0">
          <p className="text-xs text-white/90 truncate font-medium">{image.image_name}</p>
          <p className="text-xs text-white/60">{image.bboxes.length} 个标注</p>
        </div>
        <div className="absolute top-2 right-2 opacity-0 group-hover:opacity-100 transition-all duration-200 scale-75 group-hover:scale-100">
          <ZoomIn className="w-5 h-5 text-white drop-shadow-lg" />
        </div>
      </div>

      {showModal && (
        <ImageModal
          image={image}
          onClose={closeModal}
        />
      )}
    </>
  );
});

interface ImageModalProps {
  image: PoolImage;
  onClose: () => void;
}

const ImageModal = memo(function ImageModal({ image, onClose }: ImageModalProps) {
  const imageUrl = image.image_path.replace(/.*?data_pool\//, '/pool-images/');

  // Color palette for different classes - memoized
  const classColors = useMemo(() => [
    '#7C3AED', // primary
    '#10B981', // accent
    '#F59E0B', // warning
    '#EF4444', // red
    '#3B82F6', // blue
    '#EC4899', // pink
    '#8B5CF6', // purple
    '#06B6D4', // cyan
  ], []);

  return (
    <div
      className="fixed inset-0 z-[120] bg-black/95 backdrop-blur-sm flex items-center justify-center p-4 animate-fade-in"
      onClick={onClose}
    >
      <div className="absolute top-4 right-4">
        <Button variant="ghost" size="sm" onClick={onClose}>
          <X className="w-6 h-6" />
        </Button>
      </div>

      <div className="max-w-5xl w-full" onClick={(e) => e.stopPropagation()}>
        <div className="relative" style={{ paddingTop: '56.25%' }}>
          <img
            src={imageUrl}
            alt={image.image_name}
            className="absolute inset-0 w-full h-full object-contain"
          />
          {/* Draw bounding boxes */}
          <svg
            className="absolute inset-0 w-full h-full pointer-events-none"
            viewBox={`0 0 ${image.width || 1000} ${image.height || 1000}`}
            preserveAspectRatio="xMidYMid meet"
          >
            {image.bboxes.map((bbox, i) => {
              const color = classColors[bbox.class_id % classColors.length];
              // Convert normalized coords (0-1) to viewBox coords (pixels)
              const x = (bbox.cx - bbox.w / 2) * (image.width || 1000);
              const y = (bbox.cy - bbox.h / 2) * (image.height || 1000);
              const w = bbox.w * (image.width || 1000);
              const h = bbox.h * (image.height || 1000);

              return (
                <g key={i}>
                  <rect
                    x={x}
                    y={y}
                    width={w}
                    height={h}
                    fill="none"
                    stroke={color}
                    strokeWidth={2}
                    rx="2"
                  />
                  <rect
                    x={x}
                    y={y - 16}
                    width={Math.max(w, 50)}
                    height={14}
                    fill={color}
                    rx="2"
                  />
                  <text
                    x={x + 4}
                    y={y - 5}
                    fill="white"
                    fontSize="11"
                    fontWeight="600"
                    style={{ pointerEvents: 'none' }}
                  >
                    {bbox.class_name || `Class ${bbox.class_id}`}
                  </text>
                </g>
              );
            })}
          </svg>
        </div>

        {/* Image info */}
        <div className="mt-4 card p-4">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-white font-medium">{image.image_name}</p>
              <p className="text-sm text-[var(--text-secondary)]">
                {image.width} × {image.height} · {image.bboxes.length} 个标注
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              {image.bboxes.map((bbox, i) => (
                <span
                  key={i}
                  className="text-xs px-2 py-1 rounded-full"
                  style={{
                    backgroundColor: classColors[bbox.class_id % classColors.length] + '30',
                    color: classColors[bbox.class_id % classColors.length],
                  }}
                >
                  {bbox.class_name}
                </span>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
});
