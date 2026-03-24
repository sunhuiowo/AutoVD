import axios from 'axios';

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000/api';

const client = axios.create({
  baseURL: API_BASE,
  timeout: 120000, // 2 minutes for large dataset operations
});

client.interceptors.response.use(
  (response) => response,
  (error) => {
    console.error('API Error:', error);
    return Promise.reject(error);
  }
);

export interface Dataset {
  name: string;
  path: string;
  format: string;
  classes: string[];
  pool_name: string;
  image_count: number;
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
  pool_name: string;
  classes: string[];
  added_images: number;
  total_images: number;
  message?: string;
}

export interface CheckNameResult {
  available: boolean;
  suggested: string;
  original: string;
}

export const api = {
  // Datasets
  listDatasets: () => client.get<{ items: Dataset[]; total: number }>('/datasets'),
  getDataset: (name: string) => client.get<Dataset>(`/datasets/${name}`),
  registerDataset: (data: { name: string; path: string; format: string }) =>
    client.post<Dataset>('/datasets', data),
  deleteDataset: (name: string) => client.delete(`/datasets/${name}`),
  uploadDataset: (formData: FormData) =>
    client.post('/datasets/upload', formData, { headers: { 'Content-Type': 'multipart/form-data' } }),
  checkDatasetName: (name: string) =>
    client.get<CheckNameResult>('/datasets/check-name', { params: { name } }),

  // Convert
  convertDataset: (datasetName: string) =>
    client.post<ConvertResult>('/convert', null, { params: { dataset_name: datasetName } }),
  convertBatch: (datasetNames: string[]) =>
    client.post('/convert/batch', datasetNames),

  // Pools
  listPools: () => client.get<{ items: Pool[]; total: number }>('/pools'),
  getPool: (name: string) => client.get<Pool>(`/pools/${name}`),
  getPoolImages: (name: string, offset?: number, limit?: number) =>
    client.get<{ items: PoolImage[]; total: number; offset: number; limit: number }>(
      `/pools/${name}/images`,
      { params: { offset, limit } }
    ),
  filterPool: (name: string, min_bbox_size?: number, max_bboxes_per_image?: number) =>
    client.post(`/pools/${name}/filter`, null, { params: { min_bbox_size, max_bboxes_per_image } }),
  deletePool: (name: string) => client.delete(`/pools/${name}`),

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
