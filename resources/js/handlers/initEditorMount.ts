import { insertAutomaticUrl } from "@/editor/automaticUrl";
import { currentLocale, supportedLocales } from "@/editor/content";
import { createEditor } from "@/editor/createEditor";
import { createEditorFooter } from "@/editor/editorFooter";
import { editorRegistry } from "@/editor/editorRegistry";
import { installFormSubmitGuard } from "@/editor/formSubmitGuard";
import { startImageUpload } from "@/editor/imageDropUpload";
import { configureLegacyEditing } from "@/editor/legacyWarning";
import { editorText } from "@/editor/locale";
import type { MediaEmbedOptions } from "@/editor/mediaEmbed";
import { type MediaPlaybackOptions } from "@/editor/mediaPlayer";
import { type PolicyConsent } from "@/editor/policyConsent";
import { installEditorSaveSync } from "@/editor/saveSync";
import { type SocialOptions } from "@/editor/socialPolicy";
import { ensureHtmlMode, syncEditorValue } from "@/editor/stateSync";
import { createEditorToolbar, type ToolbarProfile } from "@/editor/toolbar";
import { sanitizeClientHtml } from "@/policy/runtimePolicy";
import type { Editor } from "@tiptap/core";
const LOCALE_LABELS: Record<string, string> = {
  ko: "한국어",
  en: "English",
  ja: "日本語",
  zh: "中文",
};

function showPasteLoss(status: HTMLElement, locale: string): void {
  status.dataset.tone = "warning";
  status.textContent = editorText(
    locale,
    "붙여넣기에서 지원하지 않는 서식을 제거했습니다. 필요하면 실행취소할 수 있습니다.",
  );
}

interface LocaleEditorOptions {
  containerId: string;
  mount: HTMLElement;
  name: string;
  locale: string;
  content: string;
  placeholder: string;
  editable: boolean;
  multilingual: boolean;
  toolbar: ToolbarProfile;
  imageUpload: boolean;
  dragDropImageUpload: boolean;
  pasteImageUpload: boolean;
  imageEditor: boolean;
  mediaEmbed: boolean;
  autoEmbedUrls: boolean;
  mediaOptions: MediaEmbedOptions;
  mediaPlayback: MediaPlaybackOptions;
  socialEmbeds: SocialOptions;
  videoUpload: boolean;
  videoMaxSizeMb: number;
  smartCards: boolean;
  autoSmartCards: boolean;
  imageMaxSizeMb: number;
  status: HTMLElement;
  consent: PolicyConsent;
}

interface MultilingualEditorOptions extends Omit<
  LocaleEditorOptions,
  "mount" | "locale" | "content" | "multilingual"
> {
  shell: HTMLElement;
  content: Record<string, string>;
}

export function mountLocaleEditor(options: LocaleEditorOptions): void {
  if (editorRegistry.has(options.containerId, options.locale)) return;
  const core = window.G7Core;
  options.mount.replaceChildren();
  options.mount.className = "jwsoft-tiptap-editor-frame";
  const editorMount = document.createElement("div");
  options.mount.appendChild(editorMount);
  let editor: Editor;
  editor = createEditor(
    localeConfiguration(options, editorMount, () => editor),
  );
  editorRegistry.set(options.containerId, options.locale, editor);
  installFormSubmitGuard(editor, options.status, options.locale);
  options.mount.append(createEditorFooter(editor, options.locale));

  if (!options.editable) return;

  installEditorSaveSync(editor, () =>
    syncEditorValue({
      core: window.G7Core,
      name: options.name,
      locale: options.locale,
      value: sanitizeClientHtml(editor.getHTML()),
      multilingual: options.multilingual,
    }),
  );

  const toolbar = createEditorToolbar({
    editor,
    profile: options.toolbar,
    imageUpload: options.imageUpload,
    imageEditor: options.imageEditor,
    imageMaxSizeMb: options.imageMaxSizeMb,
    mediaEmbed: options.mediaEmbed,
    mediaOptions: options.mediaOptions,
    videoUpload: options.videoUpload,
    videoMaxSizeMb: options.videoMaxSizeMb,
    smartCards: options.smartCards,
    locale: options.locale,
  });
  options.mount.insertBefore(toolbar, editorMount);

  ensureHtmlMode(core, options.name);
  configureLegacyEditing({ ...options, editor, toolbar });
}

export function mountMultilingualEditors(
  options: MultilingualEditorOptions,
): void {
  const core = window.G7Core;
  const locales = supportedLocales(core, options.content);
  const initialLocale = currentLocale(core);
  const tabs = document.createElement("div");
  tabs.className = "jwsoft-tiptap-locale-tabs";
  tabs.setAttribute("role", "tablist");
  const mounts = new Map<string, HTMLElement>();
  const contentByLocale = new Map(Object.entries(options.content));
  let activeLocale = initialLocale;

  const mountEditor = (locale: string): void => {
    const mount = mounts.get(locale);
    if (!mount) return;
    mountLocaleEditor({
      ...options,
      mount,
      locale,
      content: contentByLocale.get(locale) ?? "",
      multilingual: true,
    });
  };

  for (const locale of locales) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "jwsoft-tiptap-locale-tab";
    button.setAttribute("role", "tab");
    button.setAttribute("aria-selected", String(locale === initialLocale));
    button.textContent = LOCALE_LABELS[locale] ?? locale.toUpperCase();
    tabs.appendChild(button);

    const mount = document.createElement("div");
    mount.hidden = locale !== initialLocale;
    mounts.set(locale, mount);

    button.addEventListener("click", () => {
      if (locale === activeLocale) return;
      const previousEditor = editorRegistry.get(
        options.containerId,
        activeLocale,
      );
      if (previousEditor?.isEditable) {
        const value = sanitizeClientHtml(previousEditor.getHTML());
        contentByLocale.set(activeLocale, value);
        syncEditorValue({
          core: window.G7Core,
          name: options.name,
          locale: activeLocale,
          value,
          multilingual: true,
        });
      }
      editorRegistry.destroyLocale(options.containerId, activeLocale);
      for (const tab of tabs.querySelectorAll<HTMLButtonElement>("button")) {
        tab.setAttribute("aria-selected", String(tab === button));
      }
      for (const [candidate, candidateMount] of mounts) {
        candidateMount.hidden = candidate !== locale;
      }
      activeLocale = locale;
      mountEditor(locale);
    });
  }

  options.shell.appendChild(tabs);
  for (const mount of mounts.values()) options.shell.appendChild(mount);
  mountEditor(initialLocale);
}

function localeConfiguration(
  options: LocaleEditorOptions,
  editorMount: HTMLElement,
  getEditor: () => Editor,
): Parameters<typeof createEditor>[0] {
  const uploadAt = (files: File[], position: number): void => {
    startImageUpload({
      editor: getEditor(),
      files,
      position,
      maxSizeMb: options.imageMaxSizeMb,
      locale: options.locale,
      status: options.status,
    });
  };
  return {
    element: editorMount,
    content: options.content,
    placeholder: options.placeholder,
    editable: false,
    mediaPlayback: options.mediaPlayback,
    socialEmbeds: options.socialEmbeds,
    onUpdate: (value) => {
      if (!getEditor().isEditable) return;
      syncEditorValue({
        core: window.G7Core,
        name: options.name,
        locale: options.locale,
        value: sanitizeClientHtml(value),
        multilingual: options.multilingual,
      });
    },
    onPasteSanitized: () => showPasteLoss(options.status, options.locale),
    onImageFilesDropped:
      options.editable && options.imageUpload && options.dragDropImageUpload
        ? uploadAt
        : undefined,
    onImageFilesPasted:
      options.editable && options.imageUpload && options.pasteImageUpload
        ? uploadAt
        : undefined,
    onPlainUrlPasted:
      options.editable &&
      ((options.mediaEmbed && options.autoEmbedUrls) ||
        (options.smartCards && options.autoSmartCards))
        ? (url, position, end) =>
            insertAutomaticUrl(getEditor(), url, position, end, {
              media: options.mediaEmbed && options.autoEmbedUrls,
              cards: options.smartCards && options.autoSmartCards,
              mediaOptions: options.mediaOptions,
              locale: options.locale,
              status: options.status,
            })
        : undefined,
  };
}
