import axios from 'axios';

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000/api';

const client = axios.create({
  baseURL: API_BASE,
  timeout: 0, // No timeout for large dataset uploads
});

client.interceptors.response.use(
  (response) => response,
  (error) => {
    console.error('API Error:', error);
    return Promise.reject(error);
  }
);

export interface Dataset {
  id: string;
  name: string;
  path?: string;
  source_format?: string;
  raw_path?: string;
  format?: string;
  classes: string[];
  pool_name: string;
  status?: 'raw' | 'processing' | 'unified' | 'filtered' | 'final';
  image_count: number;
  class_count?: number;
  filtered_at?: string;
  created_at?: string;
  updated_at?: string;
}

export interface Pool {
  name: string;
  classes: string[];
  image_count: number;
  class_count: number;
  dataset_count?: number;
  datasets?: { name: string; image_count: number }[];
  created_at?: string;
}

export interface BBox {
  class_id: number;
  class_name: string;
  cx: number;
  cy: number;
  w: number;
  h: number;
}

export interface PoolImage {
  image_name: string;
  image_path: string;
  width: number;
  height: number;
  bboxes: BBox[];
}

export interface MergedDataset {
  name: string;
  created_at: string;
  source_datasets?: string[];
  total_images: number;
  after_dedup?: number;
  duplicates_removed?: number;
  splits: { train: number; val: number; test: number };
  dedup_enabled?: boolean;
}

export interface MergeResult {
  merged_name: string;
  output_path: string;
  total_images: number;
  after_dedup: number;
  duplicates_removed: number;
  train: number;
  val: number;
  test: number;
}

export interface ConvertResult {
  message: string;
  task_id?: string;
  dataset_name?: string;
  pool_name?: string;
  classes?: string[];
  added_images?: number;
  total_images?: number;
}

export interface CheckNameResult {
  available: boolean;
  suggested: string;
  original: string;
}

export interface Job {
  id: string;
  dataset_id: string;
  pool_name: string;
  phase: string;
  status: 'pending' | 'running' | 'completed' | 'failed' | 'cancelled';
  progress: number;
  error_message?: string;
  result_summary?: Record<string, any>;
  created_at: string;
  started_at?: string;
  completed_at?: string;
}

export const api = {
  // Datasets
  listDatasets: () => client.get<{ items: Dataset[]; total: number }>('/datasets'),
  getDataset: (name: string) => client.get<Dataset>(`/datasets/${name}`),
  getDatasetPreview: (name: string, poolName: string, offset?: number, limit?: number) =>
    client.get<{ items: PoolImage[]; total: number }>(`/datasets/${name}/preview`, { params: { pool_name: poolName, offset, limit } }),
  registerDataset: (data: { name: string; path: string; format: string }) =>
    client.post<Dataset>('/datasets', data),
  deleteDataset: (name: string) => client.delete(`/datasets/${name}`),
  uploadDataset: (formData: FormData) =>
    client.post('/datasets/upload', formData, { headers: { 'Content-Type': 'multipart/form-data' } }),
  checkDatasetName: (name: string) =>
    client.get<CheckNameResult>('/datasets/check-name', { params: { name } }),

  // Convert
  convertDataset: (datasetName: string, enableFilter: boolean = true) =>
    client.post<ConvertResult>('/convert', null, { params: { dataset_name: datasetName, enable_filter: enableFilter } }),
  getConvertStatus: (taskId: string) =>
    client.get<{
      status: string;
      message: string;
      result?: any;
      error?: string;
      progress?: { current: number; total: number; phase: string };
    }>(`/convert/${taskId}/status`),
  convertBatch: (datasetNames: string[]) =>
    client.post('/convert/batch', datasetNames),

  // Jobs
  createJob: (datasetId: string, phase: string = '1-2') =>
    client.post<Job>('/jobs', null, { params: { dataset_id: datasetId, phase } }),
  getJob: (jobId: string) =>
    client.get<Job>(`/jobs/${jobId}`),

  // Pools
  listPools: () => client.get<{ items: Pool[]; total: number }>('/pools'),
  getPool: (name: string) => client.get<Pool>(`/pools/${name}`),
  getPoolImages: (name: string, offset?: number, limit?: number) =>
    client.get<{ items: PoolImage[]; total: number; offset: number; limit: number }>(
      `/pools/${name}/images`,
      { params: { offset, limit } }
    ),
  filterPool: (name: string, min_bbox_size?: number, max_bboxes_per_image?: number, dedup_config?: {
    methods: { id: string; enabled: boolean; params: Record<string, any> }[];
  }) =>
    client.post(`/pools/${name}/filter`, dedup_config ? { dedup_config } : null, { params: { min_bbox_size, max_bboxes_per_image } }),
  filterDataset: (poolName: string, datasetName: string, config: {
    min_width?: number;
    min_height?: number;
    blur_threshold?: number;
    brightness_min?: number;
    brightness_max?: number;
    dedup_enabled?: boolean;
    dedup_config?: {
      methods: { id: string; enabled: boolean; params: Record<string, any> }[];
    };
  }) =>
    client.post(`/pools/${poolName}/datasets/${datasetName}/filter`, config),
  getFilterStatus: (taskId: string) =>
    client.get<{
      status: 'running' | 'done' | 'error';
      dataset_name: string;
      pool_name: string;
      message: string;
      progress?: { current: number; total: number; phase: string };
      result?: { total_images: number; passed_images: number; removed_images: number };
      error?: string;
    }>(`/pools/filter/${taskId}/status`),
  deletePool: (name: string) => client.delete(`/pools/${name}`),
  deletePoolDataset: (poolName: string, datasetName: string) =>
    client.delete(`/pools/${poolName}/datasets/${datasetName}`),

  // Merge
  mergePoolDatasets: (poolName: string, data: {
    dataset_names: string[];
    merged_name: string;
    dedup: boolean;
    train_ratio: number;
    val_ratio: number;
    test_ratio: number;
    dedup_config?: {
      methods: { id: string; enabled: boolean; params: Record<string, any> }[];
    };
  }) => client.post<MergeResult>(`/pools/${poolName}/merge-datasets`, data),
  getPoolMerged: (poolName: string) =>
    client.get<{ items: MergedDataset[]; total: number }>(`/pools/${poolName}/merged`),
  getMergedImages: (poolName: string, mergedName: string, offset?: number, limit?: number) =>
    client.get<{ items: PoolImage[]; total: number }>(
      `/pools/${poolName}/merged/${mergedName}/images`,
      { params: { offset, limit } }
    ),
  deletePoolMerged: (poolName: string, mergedName: string) =>
    client.delete(`/pools/${poolName}/merged/${mergedName}`),
  downloadMergedDataset: (poolName: string, mergedName: string) =>
    `${API_BASE}/pools/${poolName}/merged/${mergedName}/download`,

  // Formats
  listFormats: () => client.get<{ formats: string[] }>('/formats'),

  // Health
  health: () => client.get('/health'),
};
