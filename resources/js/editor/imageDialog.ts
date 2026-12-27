import { bindAsyncForm } from "@/editor/asyncEvent";
import { createDialog, type DialogHandle } from "@/editor/dialog";
import { formError, formField } from "@/editor/dialogFields";
import {
  DEFAULT_IMAGE_CLASS_TOKENS,
  imageClassTokens,
  type ImageAlignment,
  type ImageSize,
} from "@/editor/imageNode";
import { createImageUploadQueue } from "@/editor/imageUploadQueue";
import { editorText } from "@/editor/locale";
import { isAllowedEditorUrl } from "@/policy/runtimePolicy";
import type { Editor } from "@tiptap/core";

function imageDetails(locale: string, en: boolean) {
  const alt = document.createElement("input");
  alt.type = "text";
  const title = document.createElement("input");
  title.type = "text";
  const caption = document.createElement("input");
  caption.type = "text";
  const alignment = document.createElement("select");
  alignment.setAttribute("aria-label", editorText(locale, "이미지 정렬"));
  for (const [value, label] of [
    ["left", "왼쪽"],
    ["center", "가운데"],
    ["right", "오른쪽"],
  ])
    alignment.add(new Option(editorText(locale, label), value));
  const size = document.createElement("select");
  size.setAttribute("aria-label", editorText(locale, "이미지 크기"));
  for (const value of Array.from({ length: 19 }, (_, index) =>
    String(10 + index * 5),
  ))
    size.add(new Option(value + "%", value));
  alignment.value = "center";
  size.value = "100";
  const details = document.createElement("details");
  details.className = "jwsoft-image-details";
  const summary = document.createElement("summary");
  summary.textContent = en ? "Description & layout" : "이미지 설명 · 배치";
  const fields = document.createElement("div");
  fields.className = "jwsoft-detail-grid";
  fields.append(
    formField(editorText(locale, "대체 텍스트"), alt),
    formField(editorText(locale, "캡션"), caption),
    formField(editorText(locale, "제목"), title),
    formField(editorText(locale, "이미지 정렬"), alignment),
    formField(editorText(locale, "이미지 크기"), size),
  );
  details.append(summary, fields);

  return { alt, title, caption, alignment, size, details };
}

function imageForm(uploadEnabled: boolean, locale: string) {
  const en = locale === "en";
  const form = document.createElement("form");
  form.className = "jwsoft-tiptap-dialog-form jwsoft-image-form";
  const tabs = document.createElement("div");
  tabs.className = "jwsoft-dialog-tabs";
  tabs.setAttribute("role", "tablist");
  const fileTab = document.createElement("button");
  fileTab.type = "button";
  fileTab.setAttribute("role", "tab");
  fileTab.textContent = en ? "Upload" : "파일 업로드";
  const urlTab = document.createElement("button");
  urlTab.type = "button";
  urlTab.setAttribute("role", "tab");
  urlTab.textContent = en ? "From URL" : "주소로 삽입";
  if (uploadEnabled) tabs.append(fileTab);
  tabs.append(urlTab);
  const urlPanel = document.createElement("div");
  urlPanel.className = "jwsoft-image-url-panel";
  const src = document.createElement("input");
  src.type = "text";
  src.inputMode = "url";
  src.placeholder = "https://example.com/image.webp";
  const preview = document.createElement("img");
  preview.className = "jwsoft-image-preview";
  preview.alt = en ? "Image preview" : "이미지 미리보기";
  preview.hidden = true;
  src.addEventListener("change", () => {
    preview.hidden = !isAllowedEditorUrl(src.value.trim(), true);
    if (!preview.hidden) preview.src = src.value.trim();
  });
  urlPanel.append(
    formField(
      editorText(locale, uploadEnabled ? "또는 이미지 주소" : "이미지 주소"),
      src,
    ),
    preview,
  );
  const { alt, title, caption, alignment, size, details } = imageDetails(
    locale,
    en,
  );
  const error = formError();
  const actions = document.createElement("div");
  actions.className = "jwsoft-tiptap-dialog-actions";
  const cancel = document.createElement("button");
  cancel.type = "button";
  cancel.textContent = en ? "Cancel" : "취소";
  const apply = document.createElement("button");
  apply.type = "submit";
  apply.className = "jwsoft-tiptap-dialog-primary";
  apply.textContent = editorText(locale, "이미지 삽입");
  actions.append(cancel, apply);

  return {
    en,
    form,
    tabs,
    fileTab,
    urlTab,
    urlPanel,
    src,
    preview,
    alt,
    title,
    caption,
    alignment,
    size,
    details,
    error,
    actions,
    cancel,
    apply,
  };
}

export function createImageDialog(
  editor: Editor,
  trigger: HTMLButtonElement,
  uploadEnabled: boolean,
  maxSizeMb: number,
  locale: string,
): DialogHandle {
  return new ImageDialog(editor, trigger, uploadEnabled, maxSizeMb, locale)
    .handle;
}

class ImageDialog {
  private readonly ui: ReturnType<typeof imageForm>;
  private readonly queue: ReturnType<typeof createImageUploadQueue>;
  private mode: "file" | "url";
  private editing = false;
  readonly handle: DialogHandle;
  constructor(
    private readonly editor: Editor,
    trigger: HTMLButtonElement,
    private readonly uploadEnabled: boolean,
    maxSizeMb: number,
    private readonly locale: string,
  ) {
    this.ui = imageForm(uploadEnabled, locale);
    this.mode = uploadEnabled ? "file" : "url";
    this.queue = createImageUploadQueue({
      maxSizeMb,
      locale,
      onChange: () => this.refreshImageAction(),
    });
    this.ui.fileTab.addEventListener("click", () => this.selectMode("file"));
    this.ui.urlTab.addEventListener("click", () => this.selectMode("url"));
    this.ui.form.append(this.ui.tabs);
    if (this.uploadEnabled) this.ui.form.append(this.queue.element);
    this.ui.form.append(
      this.ui.urlPanel,
      this.ui.details,
      this.ui.error,
      this.ui.actions,
    );
    this.handle = createDialog({
      editor: this.editor,
      title: editorText(this.locale, "이미지"),
      trigger,
      content: this.ui.form,
      locale: this.locale,
    });
    this.ui.cancel.addEventListener("click", () => this.handle.close());
    this.handle.onClose(() => this.queue.cancel());
    this.editor.on("destroy", () => this.queue.destroy());

    trigger.addEventListener("click", () => {
      this.editing = this.editor.isActive("image");
      const attributes = this.editing ? this.editor.getAttributes("image") : {};
      this.ui.src.value =
        typeof attributes.src === "string" ? attributes.src : "";
      this.ui.alt.value =
        typeof attributes.alt === "string" ? attributes.alt : "";
      this.ui.title.value =
        typeof attributes.title === "string" ? attributes.title : "";
      this.ui.caption.value =
        typeof attributes.caption === "string" ? attributes.caption : "";
      const tokens = String(attributes.jwClassTokens ?? "");
      this.ui.alignment.value =
        ["left", "center", "right"].find((value) =>
          tokens.includes("jw-image-align-" + value),
        ) ?? "center";
      this.ui.size.value = /jw-image-size-(\d+)/.exec(tokens)?.[1] ?? "100";
      this.ui.details.open = this.editing;
      this.ui.error.hidden = true;
      this.selectMode(this.editing || !this.uploadEnabled ? "url" : "file");
      this.ui.preview.hidden = !this.editing;
      if (this.editing) this.ui.preview.src = this.ui.src.value;
      this.refreshImageAction();
      if (this.uploadEnabled) this.queue.mountNative();
    });
    bindAsyncForm(
      this.ui.form,
      this.ui.apply,
      this.ui.error,
      locale,
      this.submit,
    );
    this.selectMode(this.mode);
  }
  private refreshImageAction = () => {
    this.ui.apply.disabled =
      this.queue.busy || (this.mode === "file" && this.queue.count === 0);
    this.ui.apply.textContent = this.queue.busy
      ? this.ui.en
        ? "Uploading…"
        : "업로드 중…"
      : this.mode === "file" && !this.queue.ready
        ? this.ui.en
          ? "Upload & insert"
          : "업로드 후 삽입"
        : editorText(this.locale, this.editing ? "이미지 적용" : "이미지 삽입");
  };
  private selectMode = (value: "file" | "url") => {
    this.mode = value;
    this.queue.element.hidden = this.mode !== "file";
    this.ui.urlPanel.hidden = this.mode !== "url";
    this.ui.fileTab.setAttribute("aria-selected", String(this.mode === "file"));
    this.ui.urlTab.setAttribute("aria-selected", String(this.mode === "url"));
    if (this.mode === "url") this.ui.src.focus();
    this.refreshImageAction();
  };
  private submit = async (event: Event) => {
    event.preventDefault();
    event.stopPropagation();
    this.ui.error.hidden = true;
    if (this.queue.busy) return;
    let sources: Array<{ url: string }> = [{ url: this.ui.src.value.trim() }];
    if (this.mode === "file") {
      if (!this.queue.count) {
        this.ui.error.textContent = this.ui.en
          ? "Choose images first."
          : "먼저 이미지를 선택하세요.";
        this.ui.error.hidden = false;
        return;
      }
      if (this.editing && this.queue.count !== 1) {
        this.ui.error.textContent = this.ui.en
          ? "Choose one replacement image."
          : "교체할 이미지는 한 장만 선택하세요.";
        this.ui.error.hidden = false;
        return;
      }
      this.ui.apply.disabled = true;
      const result = await this.queue.uploadAll();
      this.ui.apply.disabled = false;
      if (!this.handle.element.open || this.editor.isDestroyed) return;
      if (!result) return;
      sources = result;
    } else if (!isAllowedEditorUrl(this.ui.src.value.trim(), true)) {
      this.ui.error.textContent = editorText(
        this.locale,
        "https 또는 상대 경로 이미지만 사용할 수 있습니다.",
      );
      this.ui.error.hidden = false;
      this.ui.src.focus();
      return;
    }
    const attributes = (url: string) => ({
      src: url,
      alt: this.ui.alt.value.trim(),
      title: this.ui.title.value.trim() || null,
      caption: this.ui.caption.value.trim(),
      jwClassTokens: imageClassTokens(
        this.ui.alignment.value as ImageAlignment,
        this.ui.size.value as ImageSize,
        this.editing
          ? this.editor.getAttributes("image").jwClassTokens
          : DEFAULT_IMAGE_CLASS_TOKENS,
      ),
    });
    if (this.editing)
      this.editor
        .chain()
        .focus()
        .updateAttributes("image", attributes(sources[0].url))
        .run();
    else
      this.editor
        .chain()
        .focus()
        .insertContent(
          sources.flatMap(({ url }) => [
            { type: "image", attrs: attributes(url) },
            { type: "paragraph" },
          ]),
        )
        .run();
    this.queue.clear();
    this.ui.form.reset();
    this.handle.close();
  };
}
