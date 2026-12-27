import { bindAsyncForm } from "@/editor/asyncEvent";
import { createDialog, type DialogHandle } from "@/editor/dialog";
import { formError, formField } from "@/editor/dialogFields";
import { editorText } from "@/editor/locale";
import { fetchLinkPreview, insertSmartCard } from "@/editor/smartCard";
import { normalizeExternalInput } from "@/editor/socialInput";
import type { Editor } from "@tiptap/core";

function cardForm(locale: string) {
  const form = document.createElement("form");
  form.className = "jwsoft-tiptap-dialog-form";
  const url = document.createElement("textarea");
  url.placeholder = "https://example.com/post\n<blockquote …>";
  const progress = document.createElement("div");
  progress.className = "jwsoft-tiptap-upload-status";
  progress.setAttribute("role", "status");
  progress.hidden = true;
  const error = formError();
  const apply = document.createElement("button");
  apply.type = "submit";
  apply.className = "jwsoft-tiptap-dialog-primary";
  apply.textContent = editorText(locale, "링크 카드 삽입");
  const fallback = document.createElement("button");
  fallback.type = "button";
  fallback.className = "jwsoft-tiptap-dialog-secondary";
  fallback.textContent =
    locale === "en" ? "Insert original link" : "원본 링크로 삽입";
  fallback.hidden = true;
  const hint = document.createElement("p");
  hint.className = "jwsoft-tiptap-dialog-hint";
  hint.textContent =
    locale === "en"
      ? "Paste a URL or official embed code for YouTube, Vimeo, X, Facebook, Instagram, or TikTok."
      : "YouTube·Vimeo·X·Facebook·Instagram·TikTok 주소 또는 공식 퍼가기 코드를 붙여넣으세요.";
  form.append(
    formField(editorText(locale, "주소 또는 퍼가기 코드"), url),
    hint,
    progress,
    error,
    fallback,
    apply,
  );

  return { form, url, progress, error, apply, fallback, hint };
}

export function createSmartCardDialog(
  editor: Editor,
  trigger: HTMLButtonElement,
  locale: string,
): DialogHandle {
  return new SmartCardDialog(editor, trigger, locale).handle;
}

class SmartCardDialog {
  private readonly ui: ReturnType<typeof cardForm>;
  private controller: AbortController | null = null;
  readonly handle: DialogHandle;
  constructor(
    private readonly editor: Editor,
    trigger: HTMLButtonElement,
    private readonly locale: string,
  ) {
    this.ui = cardForm(locale);
    this.handle = createDialog({
      editor: this.editor,
      title: editorText(this.locale, "링크 카드"),
      trigger,
      content: this.ui.form,
      locale: this.locale,
      compact: true,
    });

    this.handle.onClose(() => {
      this.controller?.abort();
      this.controller = null;
      this.ui.apply.disabled = false;
      this.ui.progress.hidden = true;
      this.ui.url.disabled = false;
      this.ui.fallback.hidden = true;
      this.ui.apply.textContent = editorText(this.locale, "링크 카드 삽입");
    });
    this.ui.url.addEventListener("input", () => {
      this.ui.fallback.hidden = true;
      this.ui.error.hidden = true;
      this.ui.apply.textContent = editorText(this.locale, "링크 카드 삽입");
    });
    this.ui.fallback.addEventListener("click", () => {
      const fallbackUrl = normalizeExternalInput(this.ui.url.value);
      if (this.controller || !fallbackUrl || this.editor.isDestroyed) return;
      this.editor
        .chain()
        .focus()
        .insertContent({
          type: "text",
          text: fallbackUrl,
          marks: [{ type: "link", attrs: { href: fallbackUrl } }],
        })
        .run();
      this.ui.form.reset();
      this.handle.close();
    });

    bindAsyncForm(
      this.ui.form,
      this.ui.apply,
      this.ui.error,
      locale,
      this.submit,
    );
  }
  private submit = async (event: Event) => {
    event.preventDefault();
    event.stopPropagation();
    if (this.controller) return;
    const request = new AbortController();
    this.controller = request;
    this.ui.error.hidden = true;
    this.ui.fallback.hidden = true;
    this.ui.url.disabled = true;
    this.ui.progress.hidden = false;
    this.ui.progress.textContent = editorText(
      this.locale,
      "링크 미리보기를 가져오는 중입니다…",
    );
    this.ui.apply.disabled = true;
    try {
      const preview = await fetchLinkPreview(
        this.ui.url.value,
        fetch,
        this.locale,
        request.signal,
      );
      if (
        request.signal.aborted ||
        !this.handle.element.open ||
        this.editor.isDestroyed
      )
        return;
      insertSmartCard(this.editor, preview);
      this.ui.form.reset();
      this.ui.progress.hidden = true;
      this.handle.close();
    } catch (previewError) {
      if (
        request.signal.aborted ||
        !this.handle.element.open ||
        this.editor.isDestroyed
      )
        return;
      this.ui.error.textContent =
        previewError instanceof Error
          ? previewError.message
          : editorText(this.locale, "링크 미리보기를 가져오지 못했습니다.");
      this.ui.error.hidden = false;
      this.ui.progress.hidden = true;
      this.ui.fallback.hidden = !normalizeExternalInput(this.ui.url.value);
      this.ui.apply.textContent =
        this.locale === "en" ? "Retry preview" : "미리보기 다시 시도";
      this.ui.url.disabled = false;
      this.ui.url.focus();
    } finally {
      if (this.controller === request) {
        this.controller = null;
        this.ui.apply.disabled = false;
        this.ui.url.disabled = false;
      }
    }
  };
}
