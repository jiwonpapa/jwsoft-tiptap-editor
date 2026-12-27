import { bindAsyncForm } from "@/editor/asyncEvent";
import { createDialog, type DialogHandle } from "@/editor/dialog";
import { formError, formField } from "@/editor/dialogFields";
import { editorIcon } from "@/editor/icons";
import { editorText } from "@/editor/locale";
import {
  insertMediaEmbed,
  normalizeMediaUrl,
  type MediaEmbedOptions,
} from "@/editor/mediaEmbed";
import { uploadEditorMedia } from "@/editor/mediaUpload";
import { uploadPhaseLabel } from "@/editor/uploadProgress";
import type { Editor } from "@tiptap/core";

function videoProgress(locale: string) {
  const progress = document.createElement("div");
  progress.className = "jwsoft-tiptap-upload-status";
  progress.setAttribute("role", "status");
  progress.setAttribute("aria-live", "polite");
  progress.hidden = true;
  const progressLabel = document.createElement("strong");
  const progressBar = document.createElement("progress");
  progressBar.max = 100;
  progressBar.setAttribute(
    "aria-label",
    locale === "en" ? "Video upload progress" : "동영상 업로드 진행률",
  );
  const progressBytes = document.createElement("span");
  progress.append(progressLabel, progressBar, progressBytes);
  progress.classList.add("jwsoft-video-progress");

  return { progress, progressLabel, progressBar, progressBytes };
}

function mediaForm(locale: string, maxSizeMb: number) {
  const form = document.createElement("form");
  form.className = "jwsoft-tiptap-dialog-form jwsoft-media-form";
  const url = document.createElement("input");
  url.type = "url";
  url.inputMode = "url";
  url.placeholder = "https://youtube.com/… / vimeo.com/… / video.mp4";
  const file = document.createElement("input");
  file.type = "file";
  file.accept = "video/mp4,.mp4";
  file.className = "jwsoft-sr-only";
  file.setAttribute("aria-label", editorText(locale, "MP4 파일"));
  const urlPanel = formField(editorText(locale, "동영상 URL"), url);
  const filePanel = document.createElement("div");
  filePanel.hidden = true;
  const dropzone = document.createElement("button");
  dropzone.type = "button";
  dropzone.className = "jwsoft-upload-dropzone";
  const dropTitle = document.createElement("strong");
  dropTitle.textContent =
    locale === "en"
      ? "Drop an MP4 here or choose a file"
      : "MP4를 끌어놓거나 파일을 선택하세요";
  const hint = document.createElement("span");
  hint.textContent =
    locale === "en"
      ? `MP4 · up to ${maxSizeMb} MB`
      : `MP4 · 최대 ${maxSizeMb}MB`;
  dropzone.append(editorIcon("upload"), dropTitle, hint);
  const fileName = document.createElement("p");
  fileName.className = "jwsoft-video-file-name";
  filePanel.append(file, dropzone, fileName);
  const { progress, progressLabel, progressBar, progressBytes } =
    videoProgress(locale);
  const error = formError();
  const apply = document.createElement("button");
  apply.type = "submit";
  apply.className = "jwsoft-tiptap-dialog-primary";
  apply.textContent = editorText(locale, "동영상 삽입");
  const tabs = document.createElement("div");
  tabs.className = "jwsoft-dialog-tabs";
  tabs.setAttribute("role", "tablist");
  tabs.setAttribute(
    "aria-label",
    locale === "en" ? "Video source" : "동영상 입력 방식",
  );
  const actions = document.createElement("div");
  actions.className = "jwsoft-tiptap-dialog-actions";
  const cancel = document.createElement("button");
  cancel.type = "button";
  cancel.textContent = locale === "en" ? "Cancel" : "취소";
  actions.append(cancel, apply);

  return {
    form,
    url,
    file,
    urlPanel,
    filePanel,
    dropzone,
    fileName,
    progress,
    progressLabel,
    progressBar,
    progressBytes,
    error,
    apply,
    tabs,
    actions,
    cancel,
  };
}

export function createMediaDialog(
  editor: Editor,
  trigger: HTMLButtonElement,
  allowed: MediaEmbedOptions,
  uploadEnabled: boolean,
  maxSizeMb: number,
  locale: string,
): DialogHandle {
  return new MediaDialog(
    editor,
    trigger,
    allowed,
    uploadEnabled,
    maxSizeMb,
    locale,
  ).handle;
}

class MediaDialog {
  private readonly ui: ReturnType<typeof mediaForm>;
  private mode: "url" | "file" = "url";
  private selectedFile: File | undefined;
  private controller: AbortController | null = null;
  readonly handle: DialogHandle;
  constructor(
    private readonly editor: Editor,
    trigger: HTMLButtonElement,
    private readonly allowed: MediaEmbedOptions,
    private readonly uploadEnabled: boolean,
    private readonly maxSizeMb: number,
    private readonly locale: string,
  ) {
    this.ui = mediaForm(locale, maxSizeMb);
    this.installInput();
    this.installTabs();
    this.ui.form.append(
      this.ui.urlPanel,
      this.ui.filePanel,
      this.ui.progress,
      this.ui.error,
      this.ui.actions,
    );
    this.handle = createDialog({
      editor: this.editor,
      title: editorText(this.locale, "동영상"),
      trigger,
      content: this.ui.form,
      locale: this.locale,
    });

    this.ui.cancel.addEventListener("click", () => this.handle.close());
    this.handle.onClose(() => {
      this.controller?.abort();
      this.controller = null;
      this.ui.apply.disabled = false;
      this.ui.file.disabled = false;
      this.ui.dropzone.disabled = false;
      this.ui.progress.hidden = true;
      this.refreshVideoAction();
    });

    bindAsyncForm(
      this.ui.form,
      this.ui.apply,
      this.ui.error,
      locale,
      this.submit,
    );
  }
  private selectFile = (selected?: File) => {
    this.selectedFile = selected;
    this.ui.fileName.textContent = selected
      ? `${selected.name} · ${(selected.size / 1024 / 1024).toFixed(1)} MB`
      : "";
    this.refreshVideoAction();
  };
  private refreshVideoAction = () => {
    this.ui.apply.disabled =
      Boolean(this.controller) || (this.mode === "file" && !this.selectedFile);
    this.ui.apply.textContent = this.controller
      ? this.locale === "en"
        ? "Uploading…"
        : "업로드 중…"
      : this.mode === "file"
        ? this.locale === "en"
          ? "Upload & insert"
          : "업로드 후 삽입"
        : editorText(this.locale, "동영상 삽입");
  };
  private installInput() {
    this.ui.dropzone.addEventListener("click", () => this.ui.file.click());
    this.ui.file.addEventListener("change", () =>
      this.selectFile(this.ui.file.files?.[0]),
    );
    this.ui.dropzone.addEventListener("dragover", (event) => {
      event.preventDefault();
      this.ui.dropzone.dataset.dragging = "true";
    });
    this.ui.dropzone.addEventListener("dragleave", () => {
      delete this.ui.dropzone.dataset.dragging;
    });
    this.ui.dropzone.addEventListener("drop", (event) => {
      event.preventDefault();
      delete this.ui.dropzone.dataset.dragging;
      if (!this.controller) this.selectFile(event.dataTransfer?.files[0]);
    });
  }
  private installTabs() {
    if (this.uploadEnabled) {
      for (const [value, label] of [
        ["url", this.locale === "en" ? "Video URL" : "동영상 주소"],
        ["file", this.locale === "en" ? "Upload MP4" : "MP4 업로드"],
      ] as const) {
        const tab = document.createElement("button");
        tab.type = "button";
        tab.role = "tab";
        tab.textContent = label;
        tab.setAttribute("aria-selected", String(this.mode === value));
        tab.addEventListener("click", () => {
          if (this.controller) return;
          this.mode = value;
          this.ui.urlPanel.hidden = this.mode !== "url";
          this.ui.url.disabled = this.mode !== "url";
          this.ui.filePanel.hidden = this.mode !== "file";
          for (const other of this.ui.tabs.querySelectorAll("button"))
            other.setAttribute("aria-selected", String(other === tab));
          this.ui.error.hidden = true;
          this.refreshVideoAction();
        });
        this.ui.tabs.append(tab);
      }
      this.ui.form.append(this.ui.tabs);
    }
  }
  private uploadCallbacks(
    request: AbortController,
  ): Pick<Parameters<typeof uploadEditorMedia>[1], "onProgress" | "onPhase"> {
    return {
      onProgress: (completed, total) => {
        if (request.signal.aborted) return;
        const percent = Math.min(100, Math.floor((completed / total) * 100));
        this.ui.progressLabel.textContent = `${this.locale === "en" ? "Uploading" : "업로드 중"} ${percent}%`;
        this.ui.progressBar.value = percent;
        this.ui.progressBytes.textContent = `${(completed / 1024 / 1024).toFixed(1)} / ${(total / 1024 / 1024).toFixed(1)} MB`;
      },
      onPhase: (phase) => {
        if (request.signal.aborted) return;
        this.ui.progressLabel.textContent = uploadPhaseLabel(
          phase,
          this.locale,
        );
        if (phase === "starting") {
          this.ui.progressBar.value = 0;
          this.ui.progressBytes.textContent = "";
        }
      },
    };
  }
  private async uploadSelected(selected: File): Promise<string | undefined> {
    const request = new AbortController();
    this.controller = request;
    this.refreshVideoAction();
    this.ui.apply.disabled = true;
    this.ui.file.disabled = true;
    this.ui.dropzone.disabled = true;
    this.ui.progress.hidden = false;
    try {
      const uploaded = await uploadEditorMedia(selected, {
        maxSizeMb: this.maxSizeMb,
        locale: this.locale,
        signal: request.signal,
        ...this.uploadCallbacks(request),
      });
      if (
        request.signal.aborted ||
        !this.handle.element.open ||
        this.editor.isDestroyed
      )
        return;
      return uploaded.url;
    } catch (uploadError) {
      if (
        request.signal.aborted ||
        !this.handle.element.open ||
        this.editor.isDestroyed
      )
        return;
      this.ui.error.textContent =
        uploadError instanceof Error
          ? uploadError.message
          : editorText(this.locale, "동영상 업로드에 실패했습니다.");
      this.ui.error.hidden = false;
      this.ui.file.disabled = false;
      this.ui.apply.disabled = false;
      this.ui.file.focus();
      return;
    } finally {
      if (this.controller === request) {
        this.controller = null;
        this.ui.apply.disabled = false;
        this.ui.file.disabled = false;
        this.ui.dropzone.disabled = false;
        this.refreshVideoAction();
      }
    }
  }
  private submit = async (event: Event) => {
    event.preventDefault();
    event.stopPropagation();
    if (this.controller) return;
    this.ui.error.hidden = true;
    let value = this.ui.url.value;
    const selected = this.mode === "file" ? this.selectedFile : undefined;
    if (this.mode === "file" && !selected) {
      this.ui.error.textContent =
        this.locale === "en" ? "Choose an MP4 file." : "MP4 파일을 선택하세요.";
      this.ui.error.hidden = false;
      return;
    }
    if (selected && this.uploadEnabled) {
      const uploaded = await this.uploadSelected(selected);
      if (uploaded === undefined) return;
      value = uploaded;
    }
    const media = normalizeMediaUrl(value, this.allowed);
    if (!media) {
      this.ui.error.textContent = editorText(
        this.locale,
        "허용된 YouTube·Vimeo·MP4 URL을 입력하십시오.",
      );
      this.ui.error.hidden = false;
      this.ui.url.focus();
      return;
    }
    if (selected) media.title = selected.name;
    insertMediaEmbed(this.editor, media);
    this.selectFile();
    this.ui.form.reset();
    this.ui.progress.hidden = true;
    this.ui.file.disabled = false;
    this.ui.apply.disabled = false;
    this.ui.error.hidden = true;
    this.handle.close();
  };
}
