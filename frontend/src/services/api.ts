import type {
  Clip,
  ClipCreate,
  ClipUpdate,
  DownloadInfo,
  Project,
  ProjectCreate,
  ProjectUpdate,
  RenderResponse,
  SEOGenerateResponse,
} from "@/types";

const API_BASE = ""; // Vite proxy handles /api -> http://127.0.0.1:8000

async function request<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...options.headers,
    },
    ...options,
  });

  if (!res.ok) {
    const errorText = await res.text();
    throw new Error(
      `API error ${res.status}: ${errorText || res.statusText}`
    );
  }

  if (res.status === 204) {
    return undefined as T;
  }

  return res.json();
}

// --- Projects ---

export const projectApi = {
  list: () => request<Project[]>("/api/projects/"),
  create: (data: ProjectCreate) =>
    request<Project>("/api/projects/", {
      method: "POST",
      body: JSON.stringify(data),
    }),
  get: (id: number) => request<Project>(`/api/projects/${id}/`),
  update: (id: number, data: ProjectUpdate) =>
    request<Project>(`/api/projects/${id}/`, {
      method: "PUT",
      body: JSON.stringify(data),
    }),
  remove: (id: number) =>
    request<void>(`/api/projects/${id}/`, { method: "DELETE" }),
  cancel: (id: number) =>
    request<Project>(`/api/projects/${id}/cancel/`, { method: "POST" }),
};

// --- Upload ---

export const uploadApi = {
  uploadVideo: async (
    projectId: number,
    file: File
  ): Promise<{
    project_id: number;
    filename: string;
    saved_as: string;
    path: string;
    size_bytes: number;
  }> => {
    const formData = new FormData();
    formData.append("file", file);

    const res = await fetch(`${API_BASE}/api/projects/${projectId}/upload/`, {
      method: "POST",
      body: formData,
      // Don't set Content-Type — browser sets it with boundary for FormData
    });

    if (!res.ok) {
      const errorText = await res.text();
      throw new Error(
        `Upload failed ${res.status}: ${errorText || res.statusText}`
      );
    }

    return res.json();
  },

  downloadUrl: async (
    projectId: number,
    url: string
  ): Promise<{
    project_id: number;
    filename: string;
    saved_as: string;
    path: string;
    size_bytes: number;
    duration?: number;
    width?: number;
    height?: number;
  }> => {
    const res = await fetch(`${API_BASE}/api/projects/${projectId}/download-url/`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ url }),
    });

    if (!res.ok) {
      const errorText = await res.text();
      throw new Error(
        `Download failed ${res.status}: ${errorText || res.statusText}`
      );
    }

    return res.json();
  },
};

// --- Analyze ---

export const analyzeApi = {
  start: (projectId: number) =>
    request<{ project_id: number; status: string; message: string }>(
      `/api/projects/${projectId}/analyze/`,
      { method: "POST" }
    ),
};

// --- Status ---

export const statusApi = {
  get: (projectId: number) =>
    request<{
      project_id: number;
      status: string;
      progress: number;
      current_step: string | null;
      error_message: string | null;
      clip_count: number;
    }>(`/api/projects/${projectId}/status/`),
};

// --- Clips ---

export const clipApi = {
  list: (projectId: number) => request<Clip[]>(`/api/clips/project/${projectId}/`),
  get: (id: number) => request<Clip>(`/api/clips/${id}/`),
  update: (id: number, data: ClipUpdate) =>
    request<Clip>(`/api/clips/${id}/`, {
      method: "PUT",
      body: JSON.stringify(data),
    }),
  remove: (id: number) =>
    request<void>(`/api/clips/${id}/`, { method: "DELETE" }),
  create: (data: ClipCreate) =>
    request<Clip>("/api/clips/", {
      method: "POST",
      body: JSON.stringify(data),
    }),
};

// --- Render ---

export const renderApi = {
  render: (
    clipId: number,
    data: { aspect_ratio: string; reframe_enabled: boolean; burn_captions: boolean }
  ) =>
    request<RenderResponse>(`/api/clips/${clipId}/render/`, {
      method: "POST",
      body: JSON.stringify(data),
    }),

  downloadInfo: (clipId: number) =>
    request<DownloadInfo>(`/api/clips/${clipId}/download/`),
};

// --- SEO ---

export const seoApi = {
  generate: (clipId: number) =>
    request<SEOGenerateResponse>(`/api/clips/${clipId}/seo/`, {
      method: "POST",
    }),
};
