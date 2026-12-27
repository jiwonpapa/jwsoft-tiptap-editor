import { sha256 } from "@/editor/mediaHash";
import { editorText } from "@/editor/locale";
import { normalizeMediaUrl } from "@/editor/mediaEmbed";
import { authorizationHeaders } from "@/g7/authorization";

const ENDPOINT = "/api/plugins/jwsoft-tiptap-editor/media/uploads";
const RETRIES = 3;

interface ApiPayload {
  success?: boolean;
  message?: string;
  data?: Record<string, unknown>;
}

interface UploadSession {
  token: string;
  chunkSize: number;
  totalParts: number;
  receivedParts: Set<number>;
}

export interface UploadedEditorMedia {
  url: string;
  originalName: string;
}

export interface MediaUploadOptions {
  maxSizeMb: number;
  locale?: string;
  request?: typeof fetch;
  onProgress?: (uploadedBytes: number, totalBytes: number) => void;
  onPhase?: (phase: "starting" | "uploading" | "processing") => void;
  signal?: AbortSignal;
}

function storageKey(file: File): string {
  return `jwsoft-tiptap-media:${file.name}:${file.size}:${file.lastModified}`;
}

function storedToken(file: File): string | null {
  try {
    const token = window.sessionStorage.getItem(storageKey(file));
    return token && /^[a-f0-9]{32}$/.test(token) ? token : null;
  } catch {
    return null;
  }
}

function rememberToken(file: File, token: string | null): void {
  try {
    if (token) window.sessionStorage.setItem(storageKey(file), token);
    else window.sessionStorage.removeItem(storageKey(file));
  } catch {
    // 사생활 보호 모드처럼 저장소가 차단된 환경에서도 현재 업로드는 계속합니다.
  }
}

async function payload(response: Response): Promise<ApiPayload> {
  try {
    return (await response.json()) as ApiPayload;
  } catch {
    return {};
  }
}

function parseSession(
  data: Record<string, unknown> | undefined,
): UploadSession | null {
  const token = data?.upload_token;
  const chunkSize = Number(data?.chunk_size);
  const totalParts = Number(data?.total_parts);
  const received = data?.received_parts;
  if (
    typeof token !== "string" ||
    !/^[a-f0-9]{32}$/.test(token) ||
    !Number.isInteger(chunkSize) ||
    chunkSize < 1 ||
    !Number.isInteger(totalParts) ||
    totalParts < 1 ||
    !Array.isArray(received)
  ) {
    return null;
  }
  return {
    token,
    chunkSize,
    totalParts,
    receivedParts: new Set(
      received
        .map(Number)
        .filter(
          (part) => Number.isInteger(part) && part >= 0 && part < totalParts,
        ),
    ),
  };
}

async function resumeSession(
  file: File,
  request: typeof fetch,
): Promise<UploadSession | null> {
  const token = storedToken(file);
  if (!token) return null;
  const response = await request(`${ENDPOINT}/${token}`, {
    credentials: "same-origin",
    headers: { Accept: "application/json", ...authorizationHeaders() },
  });
  const body = await payload(response);
  const session =
    response.ok && body.success === true ? parseSession(body.data) : null;
  if (!session) rememberToken(file, null);
  return session;
}

async function beginSession(
  file: File,
  request: typeof fetch,
  locale: string,
): Promise<UploadSession> {
  const response = await request(ENDPOINT, {
    method: "POST",
    credentials: "same-origin",
    headers: {
      Accept: "application/json",
      "Content-Type": "application/json",
      ...authorizationHeaders(),
    },
    body: JSON.stringify({ original_name: file.name, file_size: file.size }),
  });
  const body = await payload(response);
  const session =
    response.ok && body.success === true ? parseSession(body.data) : null;
  if (!session) {
    throw new Error(
      body.message ||
        editorText(locale, "동영상 업로드를 시작하지 못했습니다."),
    );
  }
  rememberToken(file, session.token);
  return session;
}

async function uploadPart(
  request: typeof fetch,
  session: UploadSession,
  part: number,
  chunk: Blob,
  checksum: string,
  locale: string,
): Promise<void> {
  let lastError: Error | null = null;
  for (let attempt = 0; attempt < RETRIES; attempt += 1) {
    try {
      const form = new FormData();
      form.append("chunk", chunk, `part-${part}.bin`);
      form.append("checksum", checksum);
      const response = await request(
        `${ENDPOINT}/${session.token}/parts/${part}`,
        {
          method: "POST",
          credentials: "same-origin",
          headers: { Accept: "application/json", ...authorizationHeaders() },
          body: form,
        },
      );
      const body = await payload(response);
      if (response.ok && body.success === true) return;
      lastError = new Error(
        body.message ||
          editorText(locale, "동영상 청크 업로드에 실패했습니다."),
      );
      if (response.status < 500) break;
    } catch (error) {
      // DOMException may originate from another realm and fail instanceof Error.
      if (
        error &&
        typeof error === "object" &&
        "name" in error &&
        error.name === "AbortError"
      )
        throw error;
      lastError =
        error instanceof Error
          ? error
          : new Error(editorText(locale, "동영상 청크 업로드에 실패했습니다."));
      if (lastError.name === "AbortError") throw lastError;
    }
  }
  throw (
    lastError ??
    new Error(editorText(locale, "동영상 청크 업로드에 실패했습니다."))
  );
}

export function validateEditorMediaFile(
  file: File,
  maxSizeMb: number,
  locale: string = "ko",
): void {
  const maximum =
    Math.max(1, Math.min(500, Math.floor(maxSizeMb))) * 1024 * 1024;
  if (
    !/\.mp4$/i.test(file.name) ||
    (file.type !== "" && file.type !== "video/mp4")
  ) {
    throw new Error(
      editorText(locale, "MP4 동영상 파일만 업로드할 수 있습니다."),
    );
  }
  if (file.size < 8 || file.size > maximum) {
    throw new Error(
      locale === "en"
        ? `Videos must be ${Math.round(maximum / 1024 / 1024)} MB or smaller.`
        : `동영상은 ${Math.round(maximum / 1024 / 1024)}MB 이하여야 합니다.`,
    );
  }
}

function uploadPartWithProgress(
  url: string,
  form: FormData,
  signal: AbortSignal | undefined,
  onProgress: (fraction: number) => void,
): Promise<Response> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    const abort = () => xhr.abort();
    const cleanup = () => signal?.removeEventListener("abort", abort);
    if (signal?.aborted) {
      reject(new DOMException("Aborted", "AbortError"));
      return;
    }
    xhr.open("POST", url);
    xhr.withCredentials = true;
    xhr.setRequestHeader("Accept", "application/json");
    for (const [key, value] of Object.entries(authorizationHeaders()))
      xhr.setRequestHeader(key, value);
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress(event.loaded / event.total);
    };
    xhr.onload = () => {
      cleanup();
      resolve(new Response(xhr.responseText, { status: xhr.status }));
    };
    xhr.onerror = () => {
      cleanup();
      reject(new Error("Network error"));
    };
    xhr.onabort = () => {
      cleanup();
      reject(new DOMException("Aborted", "AbortError"));
    };
    signal?.addEventListener("abort", abort, { once: true });
    xhr.send(form);
  });
}

export async function uploadEditorMedia(
  file: File,
  options: MediaUploadOptions,
): Promise<UploadedEditorMedia> {
  const locale = options.locale ?? "ko";
  const baseRequest = options.request ?? fetch;
  const request: typeof fetch = (input, init) => {
    if (options.signal?.aborted)
      return Promise.reject(new DOMException("Aborted", "AbortError"));
    return baseRequest(input, {
      ...init,
      ...(options.signal ? { signal: options.signal } : {}),
    });
  };
  validateEditorMediaFile(file, options.maxSizeMb, locale);
  options.onPhase?.("starting");
  let session = await resumeSession(file, request);
  session ??= await beginSession(file, request, locale);
  if (session.totalParts !== Math.ceil(file.size / session.chunkSize)) {
    rememberToken(file, null);
    throw new Error(
      editorText(locale, "동영상 업로드 세션 정보가 올바르지 않습니다."),
    );
  }

  let completed = [...session.receivedParts].reduce(
    (bytes, part) =>
      bytes + Math.min(session.chunkSize, file.size - part * session.chunkSize),
    0,
  );
  options.onPhase?.("uploading");
  options.onProgress?.(completed, file.size);
  for (let part = 0; part < session.totalParts; part += 1) {
    if (session.receivedParts.has(part)) continue;
    const chunk = file.slice(
      part * session.chunkSize,
      Math.min(file.size, (part + 1) * session.chunkSize),
    );
    const partRequest: typeof fetch = (input, init) => {
      if (
        options.onProgress &&
        !options.request &&
        init?.body instanceof FormData
      ) {
        return uploadPartWithProgress(
          String(input),
          init.body,
          options.signal,
          (fraction) => {
            options.onProgress?.(
              completed + Math.round(chunk.size * fraction),
              file.size,
            );
          },
        );
      }
      return request(input, init);
    };
    await uploadPart(
      partRequest,
      session,
      part,
      chunk,
      await sha256(chunk),
      locale,
    );
    completed += chunk.size;
    options.onProgress?.(completed, file.size);
  }

  return completeUpload(file, session, request, options, locale);
}

async function completeUpload(
  file: File,
  session: UploadSession,
  request: typeof fetch,
  options: MediaUploadOptions,
  locale: string,
): Promise<UploadedEditorMedia> {
  options.onPhase?.("processing");
  const response = await request(`${ENDPOINT}/${session.token}/complete`, {
    method: "POST",
    credentials: "same-origin",
    headers: { Accept: "application/json", ...authorizationHeaders() },
  });
  const body = await payload(response);
  const url = body.data?.download_url;
  const media =
    typeof url === "string"
      ? normalizeMediaUrl(url, { youtube: false, vimeo: false, mp4: true })
      : null;
  if (
    !response.ok ||
    body.success !== true ||
    !media ||
    media.provider !== "mp4"
  ) {
    throw new Error(
      body.message || editorText(locale, "동영상 업로드에 실패했습니다."),
    );
  }
  rememberToken(file, null);

  return { url: media.sourceUrl, originalName: file.name };
}
