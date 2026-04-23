import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { api, type PoolImage } from '../../api/client';
import { X, ChevronLeft, ChevronRight, ZoomIn } from 'lucide-react';
import { Button } from './Button';

interface PreviewModalProps {
  datasetName: string;
  poolName: string;
  onClose: () => void;
}

export function PreviewModal({ datasetName, poolName, onClose }: PreviewModalProps) {
  const [page, setPage] = useState(0);
  const pageSize = 12;

  const { data, isLoading } = useQuery({
    queryKey: ['dataset-preview', datasetName, poolName, page],
    queryFn: () => api.getDatasetPreview(datasetName, poolName, page * pageSize, pageSize),
    staleTime: 30000,
  });

  const images = data?.data?.items ?? [];
  const total = data?.data?.total ?? 0;
  const totalPages = Math.ceil(total / pageSize);

  return (
    <div className="fixed inset-0 z-[105] bg-black/80 backdrop-blur-sm flex items-center justify-center p-4 animate-fade-in">
      <div className="glass-elevated rounded-2xl w-full max-w-4xl max-h-[85vh] overflow-hidden flex flex-col">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-[var(--border-subtle)]">
          <h3 className="text-lg font-semibold text-white flex items-center gap-2">
            <ZoomIn className="w-5 h-5 text-primary-light" />
            预览: {datasetName}
          </h3>
          <Button variant="ghost" size="sm" onClick={onClose}>
            <X className="w-5 h-5" />
          </Button>
        </div>

        {/* Content */}
        <div className="flex-1 overflow-auto p-6">
          {isLoading ? (
            <div className="flex items-center justify-center h-64">
              <div className="animate-spin w-8 h-8 border-2 border-primary border-t-transparent rounded-full" />
            </div>
          ) : images.length === 0 ? (
            <div className="flex flex-col items-center justify-center h-64 text-[var(--text-secondary)]">
              <ZoomIn className="w-12 h-12 mb-4 opacity-50" />
              <p>暂无图片</p>
            </div>
          ) : (
            <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4">
              {images.map((img: PoolImage) => (
                <ImageCard key={img.image_name} image={img} />
              ))}
            </div>
          )}
        </div>

        {/* Pagination */}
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
    </div>
  );
}

function ImageCard({ image }: { image: PoolImage }) {
  const [showBboxes, setShowBboxes] = useState(false);
  const imageUrl = `/pool-images/${image.image_path.replace(/.*?data_pool\//, '')}`;

  return (
    <div
      className="relative aspect-square rounded-lg overflow-hidden bg-[var(--bg-tertiary)] group cursor-pointer"
      onClick={() => setShowBboxes(!showBboxes)}
    >
      <img
        src={imageUrl}
        alt={image.image_name}
        className="w-full h-full object-contain"
        onError={(e) => {
          (e.target as HTMLImageElement).src = 'data:image/svg+xml,<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100"><rect fill="%23333" width="100" height="100"/><text x="50" y="50" fill="%23666" font-size="12" text-anchor="middle" dominant-baseline="middle">No Image</text></svg>';
        }}
      />
      {showBboxes && image.bboxes && image.bboxes.length > 0 && (
        <svg
          className="absolute inset-0 w-full h-full"
          viewBox={`0 0 ${image.width} ${image.height}`}
          preserveAspectRatio="none"
        >
          {image.bboxes.map((bbox, i: number) => {
            const colors = ['#FF6384', '#36A2EB', '#FFCE00', '#4BC0C0', '#9966FF'];
            const color = colors[i % colors.length];
            const x = (bbox.cx - bbox.w / 2) * image.width;
            const y = (bbox.cy - bbox.h / 2) * image.height;
            const w = bbox.w * image.width;
            const h = bbox.h * image.height;
            return (
              <g key={i}>
                <rect
                  x={x}
                  y={y}
                  width={w}
                  height={h}
                  fill="none"
                  stroke={color}
                  strokeWidth="2"
                />
                <text
                  x={x + w / 2}
                  y={y - 5}
                  fill={color}
                  fontSize="12"
                  textAnchor="middle"
                >
                  {bbox.class_name}
                </text>
              </g>
            );
          })}
        </svg>
      )}
      <div className="absolute bottom-0 left-0 right-0 bg-gradient-to-t from-black/60 to-transparent p-2 opacity-0 group-hover:opacity-100 transition-opacity">
        <span className="text-xs text-white/90">{image.bboxes?.length ?? 0} 个标注</span>
      </div>
    </div>
  );
}
