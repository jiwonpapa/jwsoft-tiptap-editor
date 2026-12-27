import { installFullscreen } from "@/editor/editorFullscreen";
import { createFindReplace } from "@/editor/findReplace";
import { labelMenuAction } from "@/editor/menuControls";
import { installTextAppearance } from "@/editor/textAppearance";
import { writingButton as button } from "@/editor/writingButton";
import { WritingContext } from "@/editor/writingContext";
import type { Editor } from "@tiptap/core";
export function installWritingTools(
  editor: Editor,
  region: HTMLElement,
  toolbar: HTMLElement,
  more: HTMLElement,
  locale: string,
  imageEditorControl: HTMLButtonElement | null,
) {
  const en = locale === "en";
  const { formatting, panel, size, colorButtons, markButtons } =
    installTextAppearance(editor, region, toolbar, locale, en);
  const search = labelMenuAction(
    button(en ? "Find and replace" : "찾기 / 바꾸기", "search", () => {}),
  );
  more.append(search);
  const findDialog = createFindReplace(editor, search, locale);
  region.append(findDialog.element);

  const fullscreen = installFullscreen(region, more, en);
  const { full } = fullscreen;
  const context = new WritingContext(
    editor,
    region,
    toolbar,
    en,
    imageEditorControl,
  );
  const update = () => {
    const attributes = editor.getAttributes("jwTextStyle");
    size.value = attributes.inlineSize ?? "";
    for (const item of colorButtons)
      item.element.setAttribute(
        "aria-pressed",
        String((attributes[item.category] ?? null) === item.token),
      );
    for (const { control, mark } of markButtons)
      control.setAttribute("aria-pressed", String(editor.isActive(mark)));
    for (const control of [
      ...panel.querySelectorAll<HTMLButtonElement | HTMLSelectElement>(
        "button:not(.jwsoft-popover-close), select",
      ),
      search,
      full,
      formatting.trigger,
    ])
      control.disabled = !editor.isEditable;

    context.update();
  };
  const safeUpdate = () => {
    if (!editor.isDestroyed) update();
  };
  editor.on("selectionUpdate", safeUpdate);
  editor.on("transaction", safeUpdate);
  editor.on("update", safeUpdate);
  window.addEventListener("resize", safeUpdate);
  window.addEventListener("scroll", safeUpdate, true);
  window.visualViewport?.addEventListener("resize", safeUpdate);
  document.addEventListener("click", safeUpdate);
  editor.on("destroy", () => {
    editor.off("transaction", safeUpdate);
    editor.off("selectionUpdate", safeUpdate);
    editor.off("update", safeUpdate);
    formatting.destroy();
    context.destroy();
    fullscreen.destroy();
    window.removeEventListener("resize", safeUpdate);
    window.removeEventListener("scroll", safeUpdate, true);
    window.visualViewport?.removeEventListener("resize", safeUpdate);
    document.removeEventListener("click", safeUpdate);
  });
  // No form/style state is ever serialized; only policy mark attributes are.
  queueMicrotask(() => {
    if (!editor.isDestroyed) update();
  });
  return formatting;
}
