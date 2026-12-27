import { type DialogHandle } from "@/editor/dialog";
import { createImageDialog } from "@/editor/imageDialog";
import { editorText } from "@/editor/locale";
import { installPlainTextDialog } from "@/editor/plainTextDialog";
import { createButton, type UpdatableControl } from "@/editor/toolbarControls";
import { type ToolbarOptions } from "@/editor/toolbarTypes";
import { installWritingTools } from "@/editor/writingTools";
import { installEditorFeatures } from "@/features/registry";
import type { Editor } from "@tiptap/core";

export function installRovingKeyboard(toolbar: HTMLElement): void {
  const controls = () =>
    [
      ...toolbar.querySelectorAll<HTMLElement>(
        "button:not(:disabled), select:not(:disabled)",
      ),
    ].filter(
      (element) =>
        !element.closest("[hidden]") &&
        getComputedStyle(element).display !== "none",
    );
  const refresh = () => {
    const enabled = controls();
    const active =
      enabled.find((item) => item === document.activeElement) ??
      enabled.find((item) => item.tabIndex === 0) ??
      enabled[0];
    for (const item of toolbar.querySelectorAll<HTMLElement>("button, select"))
      item.tabIndex = item === active ? 0 : -1;
  };
  toolbar.addEventListener("jwsoft-controls-updated", refresh);
  toolbar.addEventListener("focusin", refresh);
  toolbar.addEventListener("keydown", (event) => {
    if (
      !(event.target instanceof HTMLButtonElement) ||
      !["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)
    )
      return;
    const enabled = controls(),
      current = enabled.indexOf(event.target);
    if (current < 0 || !enabled.length) return;
    event.preventDefault();
    const next =
      event.key === "Home"
        ? 0
        : event.key === "End"
          ? enabled.length - 1
          : (current + (event.key === "ArrowRight" ? 1 : -1) + enabled.length) %
            enabled.length;
    enabled[next].focus();
    refresh();
  });
}

export function installAdditionalTools(
  editor: Editor,
  region: HTMLElement,
  toolbar: HTMLElement,
  panel: HTMLElement,
  locale: string,
  imageEditorControl: HTMLButtonElement | null,
) {
  const formatting = installWritingTools(
    editor,
    region,
    toolbar,
    panel,
    locale,
    imageEditorControl,
  );
  installPlainTextDialog(editor, region, panel, locale);
  return formatting;
}

export function installImageControls(
  options: ToolbarOptions,
  group: HTMLElement,
  controls: UpdatableControl[],
  dialogs: DialogHandle[],
  locale: string,
): HTMLButtonElement | null {
  const image = createButton({
    label: editorText(locale, "이미지"),
    run: () => undefined,
  });
  group.appendChild(image);
  controls.push(image);
  dialogs.push(
    createImageDialog(
      options.editor,
      image,
      options.imageUpload,
      options.imageMaxSizeMb,
      locale,
    ),
  );
  const features = installEditorFeatures({
    editor: options.editor,
    flags: { imageEditor: options.imageEditor },
    maxSizeMb: options.imageMaxSizeMb,
    locale,
  });
  let imageEditorControl: HTMLButtonElement | null = null;
  for (const feature of features) {
    group.appendChild(feature.control);
    controls.push(feature.control);
    dialogs.push(feature.dialog);
    if (feature.id === "image-editor") imageEditorControl = feature.control;
  }
  return imageEditorControl;
}
