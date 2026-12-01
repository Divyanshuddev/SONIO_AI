import type {
  AnalysisJob,
  AudioUploadResponse,
  HistoryItem,
  StemJobState,
  SystemCapabilities,
} from "@/types/analysis";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://127.0.0.1:8000";

const LOCAL_HISTORY_KEY = "soniq_recent_analysis_ids";

export function getLocalAnalysisIds(): string[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = window.localStorage.getItem(LOCAL_HISTORY_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed)
      ? parsed.filter((x): x is string => typeof x === "string")
      : [];
  } catch {
    return [];
  }
}

export function addLocalAnalysisId(analysisId: string): void {
  if (typeof window === "undefined" || !analysisId) return;
  const existing = getLocalAnalysisIds().filter((id) => id !== analysisId);
  const next = [analysisId, ...existing].slice(0, 50);
  window.localStorage.setItem(LOCAL_HISTORY_KEY, JSON.stringify(next));
}

export function removeLocalAnalysisId(analysisId: string): void {
  if (typeof window === "undefined") return;
  const next = getLocalAnalysisIds().filter((id) => id !== analysisId);
  window.localStorage.setItem(LOCAL_HISTORY_KEY, JSON.stringify(next));
}

export function resolveApiUrl(path: string): string {
  if (path.startsWith("http://") || path.startsWith("https://")) return path;
  return `${API_BASE_URL}${path.startsWith("/") ? "" : "/"}${path}`;
}

async function apiFetch<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const headers = new Headers(options.headers || {});
  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const method = (options.method || "GET").toUpperCase();
  const maxAttempts = method === "GET" ? 3 : 1;
  let res: Response | null = null;
  let lastNetworkError: unknown = null;

  for (let attempt = 0; attempt < maxAttempts; attempt++) {
    try {
      res = await fetch(resolveApiUrl(path), {
        ...options,
        headers,
      });
      lastNetworkError = null;
      break;
    } catch (err) {
      lastNetworkError = err;
      if (attempt < maxAttempts - 1) {
        await new Promise((r) => setTimeout(r, 600 * (attempt + 1)));
      }
    }
  }

  if (!res) {
    const baseMsg =
      lastNetworkError instanceof Error ? lastNetworkError.message : "Network error";
    throw new Error(
      `Unable to reach backend (${baseMsg}). Check your connection or refresh the browser if your network/VPN changed.`
    );
  }

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const payload = await res.json();
      if (payload?.detail) {
        message =
          typeof payload.detail === "string"
            ? payload.detail
            : JSON.stringify(payload.detail);
      } else if (payload?.message) {
        message = payload.message;
      }
    } catch {
      const text = await res.text().catch(() => "");
      if (text) message = text;
    }
    throw new Error(message);
  }

  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

export function uploadAudioWithProgress(
  file: File,
  onProgress: (percent: number) => void
): Promise<AudioUploadResponse> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", resolveApiUrl("/api/audio/upload"));
    xhr.timeout = 120000;

    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) {
        const pct = Math.min(100, Math.round((event.loaded / event.total) * 100));
        onProgress(pct);
      }
    };

    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        try {
          resolve(JSON.parse(xhr.responseText) as AudioUploadResponse);
        } catch {
          reject(new Error("Invalid response from audio upload endpoint."));
        }
      } else {
        try {
          const payload = JSON.parse(xhr.responseText);
          reject(new Error(payload?.detail || `Upload failed (${xhr.status})`));
        } catch {
          reject(new Error(`Upload failed (${xhr.status})`));
        }
      }
    };

    xhr.onerror = () => {
      reject(
        new Error(
          `Cannot reach SONIQ AI backend at ${API_BASE_URL}. Ensure the FastAPI server is running.`
        )
      );
    };

    xhr.ontimeout = () => {
      reject(
        new Error(
          `Upload timed out waiting for ${API_BASE_URL}. If the server was sleeping, please try again in a few seconds.`
        )
      );
    };

    const formData = new FormData();
    formData.append("file", file);
    xhr.send(formData);
  });
}

async function triggerBlobDownload(url: string, filename: string): Promise<void> {
  const res = await fetch(resolveApiUrl(url));
  if (!res.ok) {
    const payload = await res.json().catch(() => null);
    throw new Error(payload?.detail || `Download failed (${res.status})`);
  }
  const blob = await res.blob();
  const objectUrl = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = objectUrl;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(objectUrl);
}

export const api = {
  getCapabilities: () => apiFetch<SystemCapabilities>("/api/system/capabilities"),

  startAnalysis: (audioId: string) =>
    apiFetch<AnalysisJob>("/api/analysis/start", {
      method: "POST",
      body: JSON.stringify({ audio_id: audioId }),
    }),

  getAnalysis: (analysisId: string) =>
    apiFetch<AnalysisJob>(`/api/analysis/${analysisId}`),

  getAnalysisStatus: (analysisId: string) =>
    apiFetch<
      Pick<
        AnalysisJob,
        | "analysis_id"
        | "status"
        | "current_stage"
        | "progress"
        | "stage_details"
        | "error_message"
        | "updated_at"
        | "completed_at"
      >
    >(`/api/analysis/${analysisId}/status`),

  getStems: (analysisId: string) =>
    apiFetch<StemJobState>(`/api/analysis/${analysisId}/stems`),

  startSeparation: (analysisId: string, modelName = "htdemucs") =>
    apiFetch<StemJobState>(`/api/analysis/${analysisId}/separate`, {
      method: "POST",
      body: JSON.stringify({ model_name: modelName }),
    }),

  deleteAnalysis: (analysisId: string) =>
    apiFetch<{ deleted: boolean; analysis_id: string }>(
      `/api/analysis/${analysisId}`,
      { method: "DELETE" }
    ),

  downloadReport: (analysisId: string, format: "pdf" | "json" | "csv") =>
    triggerBlobDownload(
      `/api/analysis/${analysisId}/report?format=${format}`,
      `soniq-analysis-${analysisId}.${format}`
    ),

  downloadBundle: (analysisId: string) =>
    triggerBlobDownload(
      `/api/analysis/${analysisId}/bundle`,
      `soniq-bundle-${analysisId}.zip`
    ),

  getHistory: (ids?: string[]) => {
    const query =
      ids && ids.length > 0
        ? `?ids=${encodeURIComponent(ids.join(","))}`
        : "";
    return apiFetch<{ items: HistoryItem[] }>(`/api/history${query}`);
  },
};
