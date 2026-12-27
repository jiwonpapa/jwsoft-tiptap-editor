import { editorIcon } from "@/editor/icons";
import { editorText } from "@/editor/locale";
import {
  uploadEditorImage,
  validateEditorImageFile,
  type UploadedEditorImage,
} from "@/editor/imageUpload";
import { mountG7FilePicker } from "@/g7/filePicker";

function showUploadFailure(target: HTMLElement, locale: string): void {
  target.textContent = editorText(locale, "이미지 업로드에 실패했습니다.");
  target.hidden = false;
}

interface QueueItem {
  file: File;
  preview: string;
  result?: UploadedEditorImage;
  state: "pending" | "uploading" | "done" | "error";
  controller?: AbortController;
  row: HTMLElement;
  status: HTMLElement;
  progress: HTMLProgressElement;
  retry: HTMLButtonElement;
}

interface QueueOptions {
  maxSizeMb: number;
  locale: string;
  onChange: () => void;
}

function createWorkspace(options: QueueOptions) {
  const en = options.locale === "en";
  const element = document.createElement("div");
  element.className = "jwsoft-upload-workspace";
  const picker = document.createElement("div");
  picker.className = "jwsoft-native-picker";
  const fallback = document.createElement("button");
  fallback.type = "button";
  fallback.className = "jwsoft-upload-dropzone";
  fallback.append(editorIcon("upload"));
  const label = document.createElement("strong");
  label.textContent = en
    ? "Drop images here, or browse"
    : "이미지를 끌어놓거나 파일을 선택하세요";
  const hint = document.createElement("span");
  hint.textContent = `${en ? "Up to 10 images" : "최대 10장"} · ${options.maxSizeMb}MB · JPG, PNG, GIF, WebP, AVIF`;
  fallback.append(label, hint);
  const input = document.createElement("input");
  input.type = "file";
  input.multiple = true;
  input.accept = "image/jpeg,image/png,image/gif,image/webp,image/avif";
  input.hidden = true;
  input.setAttribute("aria-label", en ? "Image files" : "이미지 파일");
  const list = document.createElement("div");
  list.className = "jwsoft-upload-list";
  list.setAttribute("aria-live", "polite");
  const error = document.createElement("p");
  error.className = "jwsoft-tiptap-dialog-error";
  error.setAttribute("role", "alert");
  error.hidden = true;
  picker.append(fallback, input);
  element.append(picker, list, error);

  return { element, picker, fallback, input, list, error };
}

export function createImageUploadQueue(options: QueueOptions) {
  return new ImageUploadQueue(options);
}

class ImageUploadQueue {
  private readonly en: boolean;
  private readonly ui: ReturnType<typeof createWorkspace>;
  private readonly items: QueueItem[] = [];
  private disposed = false;
  private uploading = false;
  private unmount: (() => void) | null = null;
  constructor(private readonly options: QueueOptions) {
    this.en = options.locale === "en";
    this.ui = createWorkspace(options);
    this.ui.fallback.addEventListener("click", () => this.ui.input.click());
    this.ui.input.addEventListener("change", () => {
      this.addFiles([...(this.ui.input.files ?? [])]);
      this.ui.input.value = "";
    });
    this.ui.fallback.addEventListener("dragover", (event) => {
      event.preventDefault();
      this.ui.fallback.dataset.dragging = "true";
    });
    this.ui.fallback.addEventListener("dragleave", () => {
      delete this.ui.fallback.dataset.dragging;
    });
    this.ui.fallback.addEventListener("drop", (event) => {
      event.preventDefault();
      delete this.ui.fallback.dataset.dragging;
      this.addFiles([...(event.dataTransfer?.files ?? [])]);
    });
  }
  get element() {
    return this.ui.element;
  }
  private update = (item: QueueItem, percent = 0) => {
    item.row.dataset.state = item.state;
    item.progress.value = percent;
    item.progress.hidden = item.state !== "uploading";
    item.retry.hidden = item.state !== "error";
    if (item.state !== "error")
      item.status.textContent =
        item.state === "done"
          ? this.en
            ? "Ready to insert"
            : "삽입 준비 완료"
          : item.state === "uploading"
            ? percent === 100
              ? this.en
                ? "Processing image…"
                : "이미지 처리 중…"
              : `${this.en ? "Uploading" : "업로드 중"} ${percent}%`
            : this.en
              ? "Ready to upload"
              : "업로드 대기";
    this.options.onChange();
  };
  private upload = async (item: QueueItem) => {
    item.controller = new AbortController();
    item.state = "uploading";
    this.update(item);
    try {
      const result = await uploadEditorImage(
        item.file,
        this.options.maxSizeMb,
        fetch,
        this.options.locale,
        {
          signal: item.controller.signal,
          onProgress: (percent) => {
            if (!this.disposed && this.items.includes(item))
              this.update(item, percent);
          },
        },
      );
      if (this.disposed || !this.items.includes(item)) return;
      if (item.controller.signal.aborted) {
        item.state = "pending";
        this.update(item);
        return;
      }
      item.result = result;
      item.state = "done";
      this.update(item, 100);
    } catch (cause) {
      if (this.disposed || !this.items.includes(item)) return;
      item.state = item.controller.signal.aborted ? "pending" : "error";
      item.status.textContent =
        cause instanceof Error
          ? cause.message
          : this.en
            ? "Upload failed"
            : "업로드 실패";
      this.update(item);
    }
  };
  private addFiles = (files: File[]) => {
    this.ui.error.hidden = true;
    for (const file of files) {
      if (this.items.some((item) => item.file === file)) continue;
      if (this.items.length >= 10) {
        this.ui.error.textContent = this.en
          ? "Choose up to 10 images at a time."
          : "한 번에 최대 10장까지 선택할 수 있습니다.";
        this.ui.error.hidden = false;
        break;
      }
      try {
        validateEditorImageFile(
          file,
          this.options.maxSizeMb,
          this.options.locale,
        );
      } catch (cause) {
        this.ui.error.textContent =
          cause instanceof Error ? cause.message : "Upload failed";
        this.ui.error.hidden = false;
        continue;
      }
      const { item, row, img, body, retry, remove } = createQueueItem(
        file,
        this.en,
      );
      remove.addEventListener("click", () => {
        item.controller?.abort();
        URL.revokeObjectURL(item.preview);
        this.items.splice(this.items.indexOf(item), 1);
        row.remove();
        this.options.onChange();
      });
      retry.addEventListener("click", () => {
        if (!this.uploading)
          this.upload(item).catch(() =>
            showUploadFailure(this.ui.error, this.options.locale),
          );
      });
      row.append(img, body, retry, remove);
      this.ui.list.append(row);
      this.items.push(item);
      this.update(item);
    }
    this.options.onChange();
  };
  clear = () => {
    for (const item of this.items) {
      item.controller?.abort();
      URL.revokeObjectURL(item.preview);
    }
    this.items.length = 0;
    this.ui.list.replaceChildren();
    this.ui.error.hidden = true;
    this.options.onChange();
  };
  mountNative = () => {
    if (this.unmount) return;
    const host = document.createElement("div");
    this.ui.picker.append(host);
    try {
      this.unmount = mountG7FilePicker(host, {
        maxSizeMb: this.options.maxSizeMb,
        onFiles: this.addFiles,
        onReady: (ready) => {
          this.ui.fallback.hidden = ready;
        },
        onError: (message) => {
          this.ui.error.textContent = message;
          this.ui.error.hidden = false;
        },
      });
    } catch {
      host.remove();
    }
    if (!this.unmount) host.remove();
  };
  get count() {
    return this.items.length;
  }
  get busy() {
    return this.items.some((item) => item.state === "uploading");
  }
  get ready() {
    return (
      this.items.length > 0 && this.items.every((item) => item.state === "done")
    );
  }
  uploadAll = async () => {
    this.uploading = true;
    try {
      for (const item of [...this.items]) {
        if (this.disposed || !this.ui.element.closest("dialog")?.open)
          return null;
        if (this.items.includes(item) && !item.result) await this.upload(item);
      }
      return this.items.length && this.items.every((item) => item.result)
        ? this.items.map((item) => item.result!)
        : null;
    } finally {
      this.uploading = false;
    }
  };
  cancel = () => {
    for (const item of this.items) item.controller?.abort();
  };
  destroy = () => {
    this.disposed = true;
    this.clear();
    this.unmount?.();
  };
}

function createQueueItem(file: File, en: boolean) {
  const row = document.createElement("div");
  row.className = "jwsoft-upload-item";
  const preview = URL.createObjectURL(file);
  const img = document.createElement("img");
  img.src = preview;
  img.alt = file.name;
  img.addEventListener("error", () => img.replaceWith(editorIcon("image")), {
    once: true,
  });
  const body = document.createElement("div");
  const name = document.createElement("strong");
  name.textContent = file.name;
  const status = document.createElement("span");
  const progress = document.createElement("progress");
  progress.max = 100;
  progress.setAttribute(
    "aria-label",
    `${file.name} ${en ? "upload progress" : "업로드 진행률"}`,
  );
  body.append(name, status, progress);
  const retry = document.createElement("button");
  retry.type = "button";
  retry.setAttribute("aria-label", `${en ? "Retry" : "재시도"}: ${file.name}`);
  retry.append(editorIcon("retry"));
  const remove = document.createElement("button");
  remove.type = "button";
  remove.setAttribute(
    "aria-label",
    `${en ? "Remove" : "선택 해제"}: ${file.name}`,
  );
  remove.append(editorIcon("close"));
  const item: QueueItem = {
    file,
    preview,
    row,
    status,
    progress,
    retry,
    state: "pending",
  };
  return { item, row, img, body, retry, remove };
}
