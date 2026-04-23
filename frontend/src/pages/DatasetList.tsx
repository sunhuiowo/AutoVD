import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api, type Dataset } from '../api/client';
import { Upload, Trash2, RefreshCw, Database, X, Filter, ZoomIn } from 'lucide-react';
import { Button } from '../components/ui/Button';
import { DatasetFilterModal } from '../components/ui/DatasetFilterModal';
import { PreviewModal } from '../components/ui/PreviewModal';

export function DatasetList() {
  const queryClient = useQueryClient();
  const [uploadModalOpen, setUploadModalOpen] = useState(false);
  const [filterModalOpen, setFilterModalOpen] = useState(false);
  const [previewModalOpen, setPreviewModalOpen] = useState(false);
  const [selectedDataset, setSelectedDataset] = useState<Dataset | null>(null);

  // 只获取 unified 状态的数据集
  const { data, isLoading, refetch } = useQuery({
    queryKey: ['datasets'],
    queryFn: () => api.listDatasets(),
  });

  // 过滤只显示 unified 状态的数据集
  const unifiedDatasets = data?.data?.items?.filter((ds: Dataset) => ds.status === 'unified') || [];

  return (
    <div className="relative w-full">
      <div className="space-y-4">
        {/* Header */}
        <div>
          <h1 className="text-2xl font-bold text-white flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-accent/20 flex items-center justify-center">
              <Database className="w-5 h-5 text-accent" />
            </div>
            数据集
            {unifiedDatasets.length > 0 && (
              <span className="text-sm text-[var(--text-secondary)] font-normal">
                ({unifiedDatasets.length})
              </span>
            )}
          </h1>
          <p className="text-sm text-[var(--text-secondary)] mt-1">
            上传并自动转换为 YOLO 格式的数据集
          </p>
        </div>

        {/* Action Bar */}
        <div className="flex items-center gap-3">
          <Button
            variant="secondary"
            size="sm"
            onClick={() => refetch()}
            leftIcon={<RefreshCw className="w-4 h-4" />}
          >
            刷新
          </Button>
          <Button
            variant="accent"
            size="sm"
            onClick={() => setUploadModalOpen(true)}
            leftIcon={<Upload className="w-4 h-4" />}
          >
            上传数据集
          </Button>
        </div>

        {/* Upload Modal */}
        {uploadModalOpen && (
          <UploadModal onClose={() => setUploadModalOpen(false)} />
        )}

        {/* Filter Modal */}
        {filterModalOpen && selectedDataset && (
          <DatasetFilterModal
            datasetName={selectedDataset.name}
            poolName={selectedDataset.pool_name}
            currentImageCount={selectedDataset.image_count}
            onClose={() => {
              setFilterModalOpen(false);
              setSelectedDataset(null);
            }}
            onSuccess={() => {
              queryClient.invalidateQueries({ queryKey: ['datasets'] });
              queryClient.invalidateQueries({ queryKey: ['pools'] });
            }}
          />
        )}

        {/* Preview Modal */}
        {previewModalOpen && selectedDataset && (
          <PreviewModal
            datasetName={selectedDataset.name}
            poolName={selectedDataset.pool_name}
            onClose={() => {
              setPreviewModalOpen(false);
              setSelectedDataset(null);
            }}
          />
        )}

        {/* Dataset Grid */}
        {isLoading ? (
          <div className="flex items-center justify-center py-12">
            <div className="animate-spin w-8 h-8 border-2 border-primary border-t-transparent rounded-full" />
          </div>
        ) : unifiedDatasets.length === 0 ? (
          <div className="card p-12 text-center">
            <div className="w-16 h-16 rounded-2xl bg-[var(--bg-tertiary)] mx-auto mb-4 flex items-center justify-center">
              <Database className="w-8 h-8 text-[var(--text-muted)]" />
            </div>
            <h3 className="text-lg font-medium text-white mb-2">暂无数据集</h3>
            <p className="text-sm text-[var(--text-secondary)]">上传 COCO/VOC/YOLO 格式的数据集</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {unifiedDatasets.map((dataset: Dataset, index: number) => (
              <DatasetCard
                key={dataset.id}
                dataset={dataset}
                animationDelay={index * 50}
                onPreview={() => {
                  setSelectedDataset(dataset);
                  setPreviewModalOpen(true);
                }}
                onFilter={() => {
                  setSelectedDataset(dataset);
                  setFilterModalOpen(true);
                }}
              />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

// Dataset Card Component
interface DatasetCardProps {
  dataset: Dataset;
  animationDelay: number;
  onPreview: () => void;
  onFilter: () => void;
}

function DatasetCard({ dataset, animationDelay, onPreview, onFilter }: DatasetCardProps) {
  const queryClient = useQueryClient();

  const deleteMutation = useMutation({
    mutationFn: () => api.deleteDataset(dataset.name),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['datasets'] });
    },
  });

  return (
    <div
      className="card p-4 hover:border-primary/50 transition-all duration-200"
      style={{
        animation: 'fade-up 0.4s var(--ease-out-expo) forwards',
        animationDelay: `${animationDelay}ms`,
        opacity: 0,
      }}
    >
      <div className="flex items-center gap-3">
        <div className="w-10 h-10 rounded-lg bg-accent/20 flex items-center justify-center">
          <Database className="w-5 h-5 text-accent" />
        </div>
        <div className="flex-1 min-w-0">
          <h3 className="font-medium text-white truncate">{dataset.name}</h3>
          <p className="text-xs text-[var(--text-muted)]">
            {dataset.image_count} 张图片 · {dataset.classes?.length ?? 0} 个类别
          </p>
        </div>
        <span className="px-2 py-0.5 text-xs rounded bg-accent/20 text-accent whitespace-nowrap">
          {dataset.source_format?.toUpperCase() || 'YOLO'}
        </span>
      </div>

      {/* Classes */}
      {dataset.classes && dataset.classes.length > 0 && (
        <div className="flex flex-wrap gap-1.5 mt-3">
          {dataset.classes.slice(0, 4).map((cls: string) => (
            <span key={cls} className="badge badge-primary">
              {cls}
            </span>
          ))}
          {dataset.classes.length > 4 && (
            <span className="text-xs text-[var(--text-muted)]">+{dataset.classes.length - 4}</span>
          )}
        </div>
      )}

      {/* Pool & Actions */}
      <div className="flex items-center justify-between mt-4 pt-3 border-t border-[var(--border-subtle)]">
        <span className="text-xs text-[var(--text-muted)]">
          池: <span className="text-primary-light">{dataset.pool_name}</span>
        </span>
        <div className="flex items-center gap-1">
          <Button
            variant="primary"
            size="sm"
            leftIcon={<ZoomIn className="w-3.5 h-3.5" />}
            onClick={onPreview}
          >
            预览
          </Button>
          <Button
            variant="secondary"
            size="sm"
            leftIcon={<Filter className="w-3.5 h-3.5" />}
            onClick={onFilter}
          >
            {dataset.status === 'filtered' ? '重新过滤' : '过滤'}
          </Button>
          <Button
            variant="ghost"
            size="sm"
            className="text-red-400 hover:text-red-300 hover:bg-red-400/10"
            onClick={() => {
              if (confirm(`确认删除数据集 "${dataset.name}"？此操作不可恢复。`)) {
                deleteMutation.mutate();
              }
            }}
            isLoading={deleteMutation.isPending}
          >
            <Trash2 className="w-4 h-4" />
          </Button>
        </div>
      </div>
    </div>
  );
}

// Upload Modal
function UploadModal({ onClose }: { onClose: () => void }) {
  const [name, setName] = useState('');
  const [format, setFormat] = useState('coco');
  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState('');
  const queryClient = useQueryClient();

  const checkAndSuggestName = async (inputName: string) => {
    if (!inputName) return;
    try {
      const res = await api.checkDatasetName(inputName);
      if (!res.data.available) {
        setName(res.data.suggested);
      }
    } catch {
      // Ignore check errors
    }
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const selectedFile = e.target.files?.[0];
    if (selectedFile) {
      setFile(selectedFile);
      const autoName = selectedFile.name.replace(/\.zip$/i, '');
      setName(autoName);
      checkAndSuggestName(autoName);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name || !file) return;
    setUploading(true);
    setError('');
    try {
      const formData = new FormData();
      formData.append('name', name);
      formData.append('source_format', format);
      formData.append('file', file);
      await api.uploadDataset(formData);
      queryClient.invalidateQueries({ queryKey: ['datasets'] });
      onClose();
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : '上传失败';
      setError(message);
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm">
      <div className="card p-6 w-full max-w-md animate-fade-in">
        <div className="flex items-center justify-between mb-4">
          <h2 className="font-semibold text-white flex items-center gap-2">
            <Upload className="w-5 h-5 text-accent" />
            上传数据集 (ZIP)
          </h2>
          <button onClick={onClose} className="text-slate-400 hover:text-white">
            <X className="w-5 h-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-slate-300 mb-1.5">数据集名称</label>
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="my_dataset"
              required
              className="input w-full"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-slate-300 mb-1.5">原始格式</label>
            <select
              value={format}
              onChange={(e) => setFormat(e.target.value)}
              className="input w-full"
            >
              <option value="coco">COCO</option>
              <option value="voc">VOC</option>
              <option value="yolo">YOLO</option>
              <option value="labelme">Labelme</option>
            </select>
          </div>

          <div>
            <label className="block text-sm font-medium text-slate-300 mb-1.5">ZIP 文件</label>
            <input
              type="file"
              accept=".zip"
              onChange={handleFileChange}
              required
              className="input w-full file:mr-4 file:py-2 file:px-4 file:rounded file:border-0 file:bg-primary/20 file:text-primary-light hover:file:bg-primary/30"
            />
          </div>

          {error && (
            <p className="text-sm text-red-400 bg-red/10 px-3 py-2 rounded">{error}</p>
          )}

          <div className="flex gap-3 pt-2">
            <Button type="button" variant="secondary" onClick={onClose} className="flex-1">
              取消
            </Button>
            <Button
              type="submit"
              variant="accent"
              isLoading={uploading}
              className="flex-1"
            >
              {uploading ? '上传中...' : '上传'}
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}
