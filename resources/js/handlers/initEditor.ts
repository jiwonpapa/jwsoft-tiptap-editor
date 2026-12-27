import { hasConflictingEditorRuntime } from "@/editor/conflict";
import {
  booleanParam,
  currentLocale,
  editorContainerId,
  resolveMultilingualContent,
  resolveSingleContent,
} from "@/editor/content";
import { editorRegistry } from "@/editor/editorRegistry";
import { injectEditorStyles } from "@/editor/editorStyles";
import { editorText } from "@/editor/locale";
import type { MediaEmbedOptions } from "@/editor/mediaEmbed";
import { mediaPlaybackOptions } from "@/editor/mediaPlayer";
import { createPolicyConsent } from "@/editor/policyConsent";
import { isEditorWriteEnabled } from "@/editor/runtimeGate";
import { socialOptions } from "@/editor/socialPolicy";
import { normalizeToolbarProfile } from "@/editor/toolbar";
import type { G7Action, InitEditorParams } from "@/g7/types";
import { mountLocaleEditor, mountMultilingualEditors } from "./initEditorMount";
function paramsFrom(action: G7Action): InitEditorParams {
  return (action.params ?? {}) as InitEditorParams;
}

function safeHeight(value: unknown): number {
  const parsed = Number(value);
  if (!Number.isFinite(parsed)) return 400;
  return Math.min(1200, Math.max(160, Math.round(parsed)));
}

function safeImageMaxSize(value: unknown): number {
  const parsed = Number(value);
  if (!Number.isFinite(parsed)) return 2;
  return Math.min(10, Math.max(1, Math.floor(parsed)));
}

function safeVideoMaxSize(value: unknown): number {
  const parsed = Number(value);
  if (!Number.isFinite(parsed)) return 200;
  return Math.min(500, Math.max(1, Math.floor(parsed)));
}

function renderFailure(container: HTMLElement, message: string): void {
  container.replaceChildren();
  const alert = document.createElement("div");
  alert.className = "jwsoft-tiptap-stage-notice";
  alert.setAttribute("role", "alert");
  alert.textContent = message;
  container.appendChild(alert);
}

function blockConflictingRuntime(container: HTMLElement): boolean {
  if (!hasConflictingEditorRuntime()) return false;
  renderFailure(
    container,
    editorText(
      currentLocale(window.G7Core),
      "sirsoft-ckeditor5가 함께 로드되어 jw-editor 시작을 차단했습니다.",
    ),
  );
  return true;
}

function createShell(
  container: HTMLElement,
  height: number,
  editable: boolean,
  locale: string,
): { shell: HTMLElement; status: HTMLElement } {
  container.replaceChildren();
  container.style.setProperty("--jwsoft-tiptap-height", `${height}px`);
  const shell = document.createElement("div");
  shell.className = "jwsoft-tiptap-shell";
  const notice = document.createElement("div");
  notice.className = "jwsoft-tiptap-status";
  notice.setAttribute("role", "status");
  notice.dataset.tone = "neutral";
  notice.textContent = editable
    ? ""
    : editorText(locale, "이 편집기는 현재 읽기 전용입니다.");
  shell.appendChild(notice);
  container.appendChild(shell);
  return { shell, status: notice };
}

export async function initEditorHandler(
  action: G7Action,
  _context: unknown,
): Promise<void> {
  const params = paramsFrom(action);
  const name = params.name ?? "content";
  const containerId = editorContainerId(name);
  editorRegistry.destroy(containerId);

  const container = document.getElementById(containerId);
  if (!container) return;

  injectEditorStyles();
  if (blockConflictingRuntime(container)) return;

  const readOnly = booleanParam(params.readOnly);
  const disabled = booleanParam(params.disabled);
  const editable = isEditorWriteEnabled(readOnly, disabled);
  const locale = currentLocale(window.G7Core);
  const { shell, status } = createShell(
    container,
    safeHeight(params.height),
    editable,
    locale,
  );
  container.setAttribute("aria-disabled", String(disabled));
  container.setAttribute("aria-readonly", String(!editable));

  const multilingual = booleanParam(params.multilingual);
  const content = multilingual
    ? resolveMultilingualContent(params, window.G7Core)
    : { [locale]: resolveSingleContent(params, window.G7Core) };
  const consent = createPolicyConsent(window.G7Core, container, content);

  const shared = {
    containerId,
    name,
    placeholder: params.placeholder ?? "",
    editable,
    ...runtimeOptions(params),
    status,
    consent,
  };
  if (multilingual) {
    mountMultilingualEditors({ ...shared, shell, content });
    return;
  }
  const mount = document.createElement("div");
  shell.appendChild(mount);
  mountLocaleEditor({
    ...shared,
    mount,
    locale,
    content: content[locale] ?? "",
    multilingual: false,
  });
}

function runtimeOptions(params: InitEditorParams) {
  const toolbar = normalizeToolbarProfile(params.toolbar);
  const imageUpload = booleanParam(params.imageUpload);
  const dragDropImageUpload = booleanParam(params.dragDropImageUpload);
  const pasteImageUpload = booleanParam(params.pasteImageUpload);
  const imageEditor = imageUpload && booleanParam(params.imageEditor);
  const mediaEmbed = booleanParam(params.mediaEmbed);
  const autoEmbedUrls = booleanParam(params.autoEmbedUrls);
  const mediaPlayback = mediaPlaybackOptions(
    params.externalMediaLoadMode,
    params.mediaAutoplay,
  );
  const mediaOptions: MediaEmbedOptions = {
    youtube: booleanParam(params.youtubeEmbed),
    vimeo: booleanParam(params.vimeoEmbed),
    mp4: booleanParam(params.mp4Embed),
  };
  const videoUpload = booleanParam(params.videoUpload);
  const videoMaxSizeMb = safeVideoMaxSize(params.videoMaxSizeMb);
  const smartCards = booleanParam(params.smartCards);
  const autoSmartCards = booleanParam(params.autoSmartCards);
  const imageMaxSizeMb = safeImageMaxSize(params.imageMaxSizeMb);

  return {
    toolbar,
    imageUpload,
    dragDropImageUpload,
    pasteImageUpload,
    imageEditor,
    mediaEmbed,
    autoEmbedUrls,
    mediaPlayback,
    mediaOptions,
    videoUpload,
    videoMaxSizeMb,
    smartCards,
    autoSmartCards,
    imageMaxSizeMb,
    socialEmbeds: socialOptions({ ...params }),
  };
}
