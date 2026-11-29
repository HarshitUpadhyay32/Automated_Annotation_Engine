// ── FastAPI communication layer ───────────────────────────────────────────────
// All API calls go through this file. Never call fetch() directly in components.

import type {
  APIResponse,
  Transcript,
  AnnotationPlan,
  StepPlan,
  ValidationReport,
  Timeline,
  VideoRenderStatus,
  TranscriptSegment,
  UploadedFile,
  FilePageInfo,
} from '@/types';

const BASE_URL = (process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000').replace(/\/+$/, '');
const API_PREFIX = `${BASE_URL}/api/v1`;

function getNetworkErrorMessage(kind: 'file' | 'audio'): string {
  if (
    BASE_URL.includes('localhost') &&
    typeof window !== 'undefined' &&
    window.location.hostname !== 'localhost' &&
    window.location.hostname !== '127.0.0.1'
  ) {
    return `Backend URL not configured (still pointing to ${BASE_URL}). Set NEXT_PUBLIC_API_URL in Netlify Environment Variables to your Render URL and redeploy.`;
  }
  return `Network error during ${kind} upload (backend: ${BASE_URL}). If using Render free tier, the server may be waking up — please wait 30s and retry.`;
}

// ── Generic fetch wrapper ─────────────────────────────────────────────────────

/** Recursively convert snake_case object keys from FastAPI into camelCase for TypeScript models. */
function toCamelCase<T>(input: unknown): T {
  if (Array.isArray(input)) {
    return input.map((item) => toCamelCase(item)) as unknown as T;
  }
  if (input !== null && typeof input === 'object') {
    const out: Record<string, unknown> = {};
    for (const [key, value] of Object.entries(input as Record<string, unknown>)) {
      const camelKey = key.replace(/_([a-z0-9])/g, (_, ch: string) => ch.toUpperCase());
      out[camelKey] = toCamelCase(value);
    }
    return out as T;
  }
  return input as T;
}

async function apiFetch<T>(
  endpoint: string,
  options?: RequestInit
): Promise<APIResponse<T>> {
  let response: Response;
  try {
    response = await fetch(`${API_PREFIX}${endpoint}`, {
      headers: {
        ...(options?.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
        ...options?.headers,
      },
      ...options,
    });
  } catch (err: unknown) {
    const detail = err instanceof Error ? err.message : 'Network error';
    throw new Error(
      `Cannot reach backend at ${BASE_URL} (${endpoint}): ${detail}. If on Render free tier, the server may be restarting or timed out — please retry in 30s.`
    );
  }

  const json = await response.json();

  if (!response.ok) {
    throw new Error(json.detail || json.error || `Request failed: ${response.status}`);
  }

  return json as APIResponse<T>;
}

// ── Health ────────────────────────────────────────────────────────────────────

export async function checkHealth(): Promise<{ status: string; gemini_configured: boolean }> {
  const res = await fetch(`${API_PREFIX}/health`);
  return res.json();
}

// ── Upload ────────────────────────────────────────────────────────────────────

export async function loadSampleData(): Promise<{
  image: { fileId: string; filename: string; fileType: string; sizeBytes: number; previewUrl: string };
  audio: { fileId: string; filename: string; fileType: string; sizeBytes: number };
}> {
  const res = await apiFetch<{
    image: { file_id: string; filename: string; file_type: string; size_bytes: number; preview_url: string };
    audio: { file_id: string; filename: string; file_type: string; size_bytes: number };
  }>('/upload/sample', { method: 'POST' });

  return {
    image: {
      fileId: res.data!.image.file_id,
      filename: res.data!.image.filename,
      fileType: res.data!.image.file_type,
      sizeBytes: res.data!.image.size_bytes,
      previewUrl: `${BASE_URL}${res.data!.image.preview_url}`,
    },
    audio: {
      fileId: res.data!.audio.file_id,
      filename: res.data!.audio.filename,
      fileType: res.data!.audio.file_type,
      sizeBytes: res.data!.audio.size_bytes,
    },
  };
}

export async function uploadImage(
  file: File,
  onProgress?: (pct: number) => void
): Promise<UploadedFile> {
  const form = new FormData();
  form.append('file', file);

  // Use XMLHttpRequest for upload progress tracking
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open('POST', `${API_PREFIX}/upload/image`);

    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable && onProgress) {
        onProgress(Math.round((e.loaded / e.total) * 100));
      }
    };

    xhr.onload = () => {
      try {
        const data = JSON.parse(xhr.responseText);
        if (xhr.status >= 200 && xhr.status < 300 && data.success) {
          const d = data.data;
          const pages: FilePageInfo[] | undefined = d.pages?.map((p: FilePageInfo) => ({
            ...p,
            preview_url: `${BASE_URL}${p.preview_url}`,
          }));
          resolve({
            fileId: d.file_id,
            filename: d.filename,
            fileType: d.file_type,
            sizeBytes: d.size_bytes,
            detectedFormat: d.detected_format,
            totalPages: d.total_pages || 1,
            selectedPage: d.selected_page || 1,
            pages,
            previewUrl: d.preview_url ? `${BASE_URL}${d.preview_url}` : undefined,
            processingStatus: d.processing_status,
          });
        } else {
          reject(new Error(data.detail || data.error || 'File upload failed'));
        }
      } catch {
        reject(new Error(`Upload failed with status ${xhr.status}`));
      }
    };

    xhr.onerror = () => reject(new Error(getNetworkErrorMessage('file')));
    xhr.send(form);
  });
}

export async function selectFilePage(
  fileId: string,
  pageNumber: number
): Promise<{ fileId: string; selectedPage: number; previewUrl: string }> {
  const res = await apiFetch<{
    file_id: string;
    selected_page: number;
    preview_url: string;
  }>('/upload/select-page', {
    method: 'POST',
    body: JSON.stringify({ file_id: fileId, page_number: pageNumber }),
  });

  return {
    fileId: res.data!.file_id,
    selectedPage: res.data!.selected_page,
    previewUrl: `${BASE_URL}${res.data!.preview_url}`,
  };
}

export async function uploadAudio(
  file: File,
  onProgress?: (pct: number) => void
): Promise<UploadedFile> {
  const form = new FormData();
  form.append('file', file);

  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open('POST', `${API_PREFIX}/upload/audio`);

    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable && onProgress) {
        onProgress(Math.round((e.loaded / e.total) * 100));
      }
    };

    xhr.onload = () => {
      try {
        const data = JSON.parse(xhr.responseText);
        if (xhr.status >= 200 && xhr.status < 300 && data.success) {
          const d = data.data;
          resolve({
            fileId: d.file_id,
            filename: d.filename,
            fileType: d.file_type,
            sizeBytes: d.size_bytes,
            detectedFormat: d.detected_format,
            duration: d.duration,
            normalized: d.normalized,
            processingStatus: d.processing_status,
          });
        } else {
          reject(new Error(data.detail || data.error || 'Audio upload failed'));
        }
      } catch {
        reject(new Error(`Audio upload failed with status ${xhr.status}`));
      }
    };

    xhr.onerror = () => reject(new Error(getNetworkErrorMessage('audio')));
    xhr.send(form);
  });
}

// ── Transcription ─────────────────────────────────────────────────────────────

export async function transcribeAudio(
  audioFileId: string,
  sessionId: string
): Promise<Transcript> {
  const params = new URLSearchParams({ audio_file_id: audioFileId, session_id: sessionId });
  const res = await apiFetch<unknown>(`/transcription/transcribe?${params}`, {
    method: 'POST',
  });
  return toCamelCase<Transcript>(res.data!);
}

export async function getTranscript(sessionId: string): Promise<Transcript> {
  const res = await apiFetch<unknown>(`/transcription/transcript/${sessionId}`);
  return toCamelCase<Transcript>(res.data!);
}

export async function updateTranscript(
  sessionId: string,
  segments: TranscriptSegment[]
): Promise<Transcript> {
  const res = await apiFetch<unknown>(`/transcription/transcript/${sessionId}`, {
    method: 'PUT',
    body: JSON.stringify({ session_id: sessionId, segments }),
  });
  return toCamelCase<Transcript>(res.data!);
}

// ── Annotation ────────────────────────────────────────────────────────────────

export async function generateAnnotationPlan(
  sessionId: string,
  imageFileId: string
): Promise<{ annotationPlan: AnnotationPlan; stepPlan: StepPlan; validationReport: ValidationReport }> {
  const params = new URLSearchParams({ session_id: sessionId, image_file_id: imageFileId });
  const res = await apiFetch<{
    annotation_plan: unknown;
    step_plan: unknown;
    validation_report: unknown;
  }>(`/annotation/understand?${params}`, { method: 'POST' });

  return {
    annotationPlan: toCamelCase<AnnotationPlan>(res.data!.annotation_plan),
    stepPlan: toCamelCase<StepPlan>(res.data!.step_plan),
    validationReport: toCamelCase<ValidationReport>(res.data!.validation_report),
  };
}

export async function generateTimeline(
  sessionId: string,
  audioFileId: string
): Promise<Timeline> {
  const params = new URLSearchParams({ audio_file_id: audioFileId });
  const res = await apiFetch<{ timeline: unknown }>(
    `/annotation/timeline/${sessionId}?${params}`,
    { method: 'POST' }
  );
  return toCamelCase<Timeline>(res.data!.timeline);
}

// ── Video Rendering ───────────────────────────────────────────────────────────

export async function startVideoRender(
  sessionId: string,
  imageFileId: string,
  audioFileId: string
): Promise<{ videoId: string }> {
  const res = await apiFetch<{ video_id: string }>(`/video/render`, {
    method: 'POST',
    body: JSON.stringify({
      session_id: sessionId,
      image_file_id: imageFileId,
      audio_file_id: audioFileId,
    }),
  });
  return { videoId: res.data!.video_id };
}

export async function getRenderStatus(videoId: string): Promise<VideoRenderStatus> {
  const res = await apiFetch<{
    video_id: string;
    status: string;
    progress: number;
    video_url: string | null;
    download_url: string | null;
    error: string | null;
  }>(`/video/status/${videoId}`);

  const d = res.data!;
  const resolveUrl = (path: string | null) => {
    if (!path) return null;
    if (path.startsWith('http://') || path.startsWith('https://')) return path;
    if (path.startsWith('/api/v1')) return `${BASE_URL}${path}`;
    return `${API_PREFIX}${path}`;
  };
  return {
    videoId: d.video_id,
    status: d.status as VideoRenderStatus['status'],
    progress: d.progress,
    videoUrl: resolveUrl(d.video_url),
    downloadUrl: resolveUrl(d.download_url),
    error: d.error,
  };
}

export function getVideoStreamUrl(videoId: string): string {
  return `${API_PREFIX}/video/stream/${videoId}`;
}

export function getVideoDownloadUrl(videoId: string): string {
  return `${API_PREFIX}/video/download/${videoId}`;
}
