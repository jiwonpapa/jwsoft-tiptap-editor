import type { InlineCategory } from "@/editor/inlineStyle";
import { labelMenuAction } from "@/editor/menuControls";
import { createPopover } from "@/editor/popover";
import { writingButton as button } from "@/editor/writingButton";
import { EDITOR_POLICY } from "@/generated/editorPolicy";
import type { Editor } from "@tiptap/core";

export function installTextAppearance(
  editor: Editor,
  region: HTMLElement,
  toolbar: HTMLElement,
  locale: string,
  en: boolean,
) {
  const formatting = createPopover(
    en ? "Text appearance" : "글자 모양",
    "text",
    { editor, locale },
  );
  const panel = formatting.panel;
  const inlineLabels: Record<InlineCategory, string> = {
    inlineSize: en ? "Font size" : "글자 크기",
    textColor: en ? "Text color" : "글자색",
    highlight: en ? "Highlight" : "강조색",
  };
  const labels: Record<string, string> = en
    ? {
        gray: "Gray",
        red: "Red",
        orange: "Orange",
        green: "Green",
        blue: "Blue",
        purple: "Purple",
        yellow: "Yellow",
        pink: "Pink",
      }
    : {
        gray: "회색",
        red: "빨강",
        orange: "주황",
        green: "초록",
        blue: "파랑",
        purple: "보라",
        yellow: "노랑",
        pink: "분홍",
      };
  const size = document.createElement("select");
  size.className = "jwsoft-tiptap-select";
  size.setAttribute("aria-label", inlineLabels.inlineSize);
  size.add(new Option(en ? "Default" : "기본", ""));
  for (const token of EDITOR_POLICY.classTokens.inlineSize)
    size.add(new Option(`${token.split("-").slice(-1)[0]} px`, token));
  size.addEventListener("change", () =>
    editor
      .chain()
      .focus()
      .setMark("jwTextStyle", { inlineSize: size.value || null })
      .run(),
  );
  const sizeLabel = document.createElement("label");
  sizeLabel.className = "jwsoft-format-row";
  sizeLabel.append(document.createTextNode(inlineLabels.inlineSize), size);
  panel.append(sizeLabel);
  const colorButtons: Array<{
    element: HTMLButtonElement;
    category: InlineCategory;
    token: string | null;
  }> = [];
  populateColors(
    editor,
    en,
    panel,
    inlineLabels,
    labels,
    formatting,
    colorButtons,
  );
  toolbar.insertBefore(formatting.trigger, toolbar.lastElementChild);
  region.append(panel);
  const markButtons = populateMarks(editor, panel, en);

  return { formatting, panel, size, colorButtons, markButtons };
}

function populateColors(
  editor: Editor,
  en: boolean,
  panel: HTMLElement,
  inlineLabels: Record<InlineCategory, string>,
  labels: Record<string, string>,
  formatting: ReturnType<typeof createPopover>,
  colorButtons: Array<{
    element: HTMLButtonElement;
    category: InlineCategory;
    token: string | null;
  }>,
) {
  for (const category of ["textColor", "highlight"] as const) {
    const label = document.createElement("p");
    label.className = "jwsoft-menu-label";
    label.textContent = inlineLabels[category];
    panel.append(label);
    const grid = document.createElement("div");
    grid.className = "jwsoft-color-grid";
    for (const token of [null, ...EDITOR_POLICY.classTokens[category]]) {
      const name = token
        ? labels[token.split("-").slice(-1)[0]]
        : en
          ? "Default"
          : "기본";
      const control = button(
        `${inlineLabels[category]}: ${name}`,
        category === "textColor" ? "text" : "highlight",
        () => {
          editor
            .chain()
            .focus()
            .setMark("jwTextStyle", { [category]: token })
            .run();
          formatting.close("editor");
        },
      );
      if (token) control.classList.add(token);
      control.dataset.editorCommand = "true";
      grid.append(control);
      colorButtons.push({ element: control, category, token });
    }
    panel.append(grid);
  }
}

function populateMarks(editor: Editor, panel: HTMLElement, en: boolean) {
  const advanced = document.createElement("div");
  advanced.className = "jwsoft-menu-section";
  const marks = [
    ["strike", "strike", en ? "Strikethrough" : "취소선"],
    ["code", "code", en ? "Code" : "코드"],
    ["subscript", "subscript", en ? "Subscript" : "아래 첨자"],
    ["superscript", "superscript", en ? "Superscript" : "위 첨자"],
  ] as const;
  const markButtons = marks.map(([mark, icon, label]) => {
    const control = labelMenuAction(
      button(label, icon, () => editor.chain().focus().toggleMark(mark).run()),
    );
    advanced.append(control);
    return { control, mark };
  });
  advanced.append(
    labelMenuAction(
      button(en ? "Clear formatting" : "서식 지우기", "clear", () => {
        const chain = editor.chain().focus().unsetAllMarks().clearNodes();
        for (const category of [
          "textSize",
          "alignment",
          "spacing",
          "indentation",
        ] as const)
          chain.setClassToken(category, null);
        chain.run();
      }),
    ),
  );
  panel.append(advanced);

  return markButtons;
}
