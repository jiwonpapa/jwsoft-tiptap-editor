import { activeClassToken } from "@/editor/classTokens";
import { editorIcon, iconForLabel } from "@/editor/icons";
import { editorText } from "@/editor/locale";
import { tokenLabels } from "@/editor/toolbarLabels";
import { EDITOR_POLICY } from "@/generated/editorPolicy";
import type { Editor } from "@tiptap/core";

export interface ButtonOptions {
  label: string;
  title?: string;
  run: () => void;
  active?: () => boolean;
  enabled?: () => boolean;
}

export function createButton(options: ButtonOptions): HTMLButtonElement {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "jwsoft-tiptap-tool";
  const icon = iconForLabel(options.label);
  if (icon) {
    button.append(editorIcon(icon));
    const label = document.createElement("span");
    label.className = "jwsoft-sr-only";
    label.textContent = options.label;
    button.append(label);
  } else button.textContent = options.label;
  button.dataset.tooltip = options.title ?? options.label;
  button.title = options.title ?? options.label;
  button.setAttribute("aria-label", options.title ?? options.label);
  if (options.active) button.setAttribute("aria-pressed", "false");
  button.addEventListener("click", options.run);
  Object.assign(button, {
    __jwsoftUpdate: (editable: boolean) => {
      button.disabled = !editable || !(options.enabled?.() ?? true);
      if (options.active) {
        button.setAttribute("aria-pressed", String(options.active()));
      }
    },
  });
  return button;
}

export type UpdatableControl = HTMLElement & {
  __jwsoftUpdate?: (editable: boolean) => void;
};

export function createGroup(label: string): HTMLElement {
  const group = document.createElement("div");
  group.className = "jwsoft-tiptap-tool-group";
  group.setAttribute("role", "group");
  group.setAttribute("aria-label", label);
  return group;
}

export function createBlockSelect(
  editor: Editor,
  locale: string,
): HTMLSelectElement {
  const select = document.createElement("select");
  select.className = "jwsoft-tiptap-select";
  select.setAttribute("aria-label", editorText(locale, "문단 종류"));
  const blocks = [
    ["paragraph", "본문"],
    ["heading-2", "제목 2"],
    ["heading-3", "제목 3"],
    ["heading-4", "제목 4"],
    ["codeBlock", "코드 블록"],
  ] as const;
  for (const [value, label] of blocks) {
    select.add(new Option(editorText(locale, label), value));
  }
  select.addEventListener("change", () => {
    const chain = editor.chain().focus();
    if (select.value === "paragraph") chain.setParagraph().run();
    else if (select.value === "heading-2") chain.setHeading({ level: 2 }).run();
    else if (select.value === "heading-3") chain.setHeading({ level: 3 }).run();
    else if (select.value === "heading-4") chain.setHeading({ level: 4 }).run();
    else if (select.value === "codeBlock") chain.setCodeBlock().run();
  });
  Object.assign(select, {
    __jwsoftUpdate: (editable: boolean) => {
      select.disabled = !editable;
      if (editor.isActive("heading", { level: 2 })) select.value = "heading-2";
      else if (editor.isActive("heading", { level: 3 }))
        select.value = "heading-3";
      else if (editor.isActive("heading", { level: 4 }))
        select.value = "heading-4";
      else if (editor.isActive("codeBlock")) select.value = "codeBlock";
      else select.value = "paragraph";
    },
  });
  return select;
}

export function createTokenSelect(
  editor: Editor,
  category: "textSize" | "alignment" | "spacing",
  label: string,
  locale: string,
): HTMLSelectElement {
  const select = document.createElement("select");
  select.className = "jwsoft-tiptap-select";
  select.setAttribute("aria-label", editorText(locale, label));
  select.add(new Option(editorText(locale, label), ""));
  for (const token of EDITOR_POLICY.classTokens[category]) {
    select.add(
      new Option(
        editorText(locale, tokenLabels[category]?.[token] ?? token),
        token,
      ),
    );
  }
  select.addEventListener("change", () => {
    editor
      .chain()
      .focus()
      .setClassToken(category, select.value || null)
      .run();
  });
  Object.assign(select, {
    __jwsoftUpdate: (editable: boolean) => {
      select.disabled = !editable;
      select.value = activeClassToken(editor, category) ?? "";
    },
  });
  return select;
}

export function nextIndentationToken(
  editor: Editor,
  direction: 1 | -1,
): string | null | undefined {
  const tokens = EDITOR_POLICY.classTokens.indentation;
  const current = activeClassToken(editor, "indentation");
  const currentIndex = current
    ? (tokens as readonly string[]).indexOf(current)
    : -1;
  const nextIndex = currentIndex + direction;
  if (nextIndex < -1 || nextIndex >= tokens.length) return undefined;
  return nextIndex === -1 ? null : tokens[nextIndex];
}

export function canChangeIndentation(
  editor: Editor,
  direction: 1 | -1,
): boolean {
  if (editor.isActive("listItem")) {
    return direction === 1
      ? editor.can().sinkListItem("listItem")
      : editor.can().liftListItem("listItem");
  }
  const token = nextIndentationToken(editor, direction);
  return (
    token !== undefined && editor.can().setClassToken("indentation", token)
  );
}

export function changeIndentation(editor: Editor, direction: 1 | -1): boolean {
  if (editor.isActive("listItem")) {
    return direction === 1
      ? editor.chain().focus().sinkListItem("listItem").run()
      : editor.chain().focus().liftListItem("listItem").run();
  }
  const token = nextIndentationToken(editor, direction);
  if (token === undefined) return false;
  return editor.chain().focus().setClassToken("indentation", token).run();
}
