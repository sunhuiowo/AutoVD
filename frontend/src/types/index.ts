export interface Dataset {
  id: string;
  name: string;
  source_format: string;
  raw_path: string;
  detected_classes: string[];
  pool_name: string;
  status: 'raw' | 'processing' | 'unified' | 'filtered' | 'final';
  image_count: number;
  class_count: number;
  created_at: string;
  updated_at: string;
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

export interface Pool {
  name: string;
  classes: string[];
  image_count: number;
  status: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export type WSMessage =
  | { type: 'progress'; job_id: string; progress: number; phase: string; message: string }
  | { type: 'phase_complete'; job_id: string; phase: string; summary?: any }
  | { type: 'completed'; job_id: string; result?: any }
  | { type: 'failed'; job_id: string; error: string }
  | { type: 'ping' }
  | { type: 'subscribed'; job_id: string };

export interface DedupMethod {
  id: 'phash' | 'ahash' | 'dhash' | 'clip';
  enabled: boolean;
  params: Record<string, any>;
}

export interface DedupConfig {
  methods: DedupMethod[];
}
