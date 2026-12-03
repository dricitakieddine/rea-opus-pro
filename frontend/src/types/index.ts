export type ProjectStatus =
  | "QUEUED"
  | "DOWNLOADING"
  | "EXTRACTING"
  | "TRANSCRIBING"
  | "ANALYZING"
  | "DETECTING_CLIPS"
  | "RANKING"
  | "GENERATING"
  | "READY"
  | "COMPLETE"
  | "CANCELLED"
  | "ERROR";

export type ClipStatus = "PENDING" | "GENERATING" | "READY" | "ERROR";

export type AspectRatio = "9:16" | "1:1" | "16:9";

export interface Clip {
  id: number;
  project_id: number;
  start_time: number;
  end_time: number;
  duration: number;
  score: number;
  score_reasons: string | null;
  score_vector: string | null;
  content_type: string | null;
  transcript_text: string | null;
  status: ClipStatus;
  error_message: string | null;
  rendered_path: string | null;
  srt_path: string | null;
  aspect_ratio: AspectRatio;
  reframe_enabled: boolean;
  seo_title: string | null;
  seo_description: string | null;
  seo_hashtags: string | null;
  seo_keywords: string | null;
  seo_hook: string | null;
  created_at: string;
  updated_at: string | null;
  rendered_at: string | null;
}

export interface Project {
  id: number;
  title: string;
  description: string | null;
  status: ProjectStatus;
  error_message: string | null;
  source_filename: string | null;
  source_path: string | null;
  source_duration: number | null;
  source_fps: number | null;
  source_width: number | null;
  source_height: number | null;
  source_size_bytes: number | null;
  transcript_language: string | null;
  transcript_text: string | null;
  created_at: string;
  updated_at: string | null;
  completed_at: string | null;
  clip_count: number;
  clips?: Clip[];
}

export interface ProjectCreate {
  title: string;
  description?: string;
}

export interface ProjectUpdate {
  title?: string;
  description?: string;
}

export interface ClipCreate {
  project_id: number;
  start_time: number;
  end_time: number;
  aspect_ratio?: AspectRatio;
  reframe_enabled?: boolean;
}

export interface ClipUpdate {
  start_time?: number;
  end_time?: number;
  aspect_ratio?: AspectRatio;
  reframe_enabled?: boolean;
  seo_title?: string;
  seo_description?: string;
  seo_hashtags?: string;
  seo_keywords?: string;
  seo_hook?: string;
}

export interface ProcessingStatus {
  project_id: number;
  status: string;
  progress: number;
  current_step: string | null;
  error_message: string | null;
  clip_count: number;
}

export interface SEOGenerateResponse {
  clip_id: number;
  seo_title: string | null;
  seo_description: string | null;
  seo_hashtags: string | null;
  seo_keywords: string | null;
  seo_hook: string | null;
}

export interface RenderRequest {
  clip_id: number;
  aspect_ratio: AspectRatio;
  reframe_enabled: boolean;
  burn_captions: boolean;
}

export interface RenderResponse {
  clip_id: number;
  status: string;
  message: string;
}

export interface DownloadInfo {
  clip_id: number;
  filename: string;
  path: string;
  size_bytes: number;
}