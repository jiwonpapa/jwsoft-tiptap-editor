import {
  activeClassToken,
  type ClassTokenCategory,
} from "@/editor/classTokens";
import { type EditorIcon } from "@/editor/icons";
import { installImageContextTools } from "@/editor/imageContextTools";
import { writingButton as button } from "@/editor/writingButton";
import { EDITOR_POLICY } from "@/generated/editorPolicy";
import type { Editor } from "@tiptap/core";
import { NodeSelection } from "@tiptap/pm/state";

export class WritingContext {
  private readonly context = document.createElement("div");
  private contextKind = "";
  private readonly contextButtons: Array<{
    button: HTMLButtonElement;
    can: () => boolean;
  }> = [];
  constructor(
    private readonly editor: Editor,
    private readonly region: HTMLElement,
    private readonly toolbar: HTMLElement,
    private readonly en: boolean,
    private readonly imageEditorControl: HTMLButtonElement | null,
  ) {
    this.context.className = "jwsoft-context-tools";
    this.context.popover = "manual";
    this.context.setAttribute("role", "toolbar");
    region.append(this.context);
  }
  private add = (
    label: string,
    icon: EditorIcon,
    run: () => void,
    can: () => boolean = () => true,
  ) => {
    const control = button(label, icon, run);
    this.contextButtons.push({
      button: this.context.appendChild(control),
      can,
    });
    return control;
  };
  private openMain = (label: string) => {
    [...this.region.querySelectorAll<HTMLButtonElement>("button")]
      .find((control) => control.getAttribute("aria-label") === label)
      ?.click();
  };
  private selectToken = (
    category: ClassTokenCategory,
    label: string,
    tokenLabels: string[],
  ) => {
    const select = document.createElement("select");
    select.className = "jwsoft-tiptap-select";
    select.setAttribute("aria-label", label);
    select.dataset.category = category;
    select.add(new Option(label, ""));
    EDITOR_POLICY.classTokens[category].forEach((token, index) =>
      select.add(new Option(tokenLabels[index] ?? token, token)),
    );
    select.value = activeClassToken(this.editor, category) ?? "";
    select.addEventListener("change", () =>
      this.editor
        .chain()
        .focus()
        .setClassToken(category, select.value || null)
        .run(),
    );
    this.context.append(select);
  };
  private rebuildContext = (kind: string) => {
    this.context.replaceChildren();
    this.contextButtons.length = 0;
    this.contextKind = kind;
    this.context.setAttribute(
      "aria-label",
      this.en
        ? `${kind} tools`
        : `${kind === "image" ? "이미지" : kind === "table" ? "표" : "선택 영역"} 편집 도구`,
    );
    if (kind === "image") {
      installImageContextTools(
        this.editor,
        this.en,
        this.imageEditorControl,
        this.add,
        () => this.openMain(this.en ? "Image" : "이미지"),
      );
    } else if (kind === "table") {
      this.installTableTools();
    } else {
      this.add(this.en ? "Selection: bold" : "선택 영역: 굵게", "bold", () =>
        this.editor.chain().focus().toggleBold().run(),
      );
      this.add(
        this.en ? "Selection: italic" : "선택 영역: 기울임",
        "italic",
        () => this.editor.chain().focus().toggleItalic().run(),
      );
      this.add(
        this.en ? "Selection: underline" : "선택 영역: 밑줄",
        "underline",
        () => this.editor.chain().focus().toggleUnderline().run(),
      );
      this.add(this.en ? "Selection: link" : "선택 영역: 링크", "link", () =>
        this.openMain(this.en ? "Link" : "링크"),
      );
    }
  };
  private installTableTools() {
    this.add(this.en ? "Add row" : "행 추가", "rows", () =>
      this.editor.chain().focus().addRowAfter().run(),
    );
    this.add(this.en ? "Delete row" : "행 삭제", "remove", () =>
      this.editor.chain().focus().deleteRow().run(),
    );
    this.add(this.en ? "Add column" : "열 추가", "columns", () =>
      this.editor.chain().focus().addColumnAfter().run(),
    );
    this.add(this.en ? "Delete column" : "열 삭제", "remove", () =>
      this.editor.chain().focus().deleteColumn().run(),
    );
    this.add(
      this.en ? "Merge cells" : "셀 병합",
      "merge",
      () => this.editor.chain().focus().mergeCells().run(),
      () => this.editor.can().mergeCells(),
    );
    this.add(
      this.en ? "Split cell" : "셀 분할",
      "split",
      () => this.editor.chain().focus().splitCell().run(),
      () => this.editor.can().splitCell(),
    );
    this.add(this.en ? "Toggle header row" : "머리글 행 전환", "table", () =>
      this.editor.chain().focus().toggleHeaderRow().run(),
    );
    this.add(this.en ? "Delete table" : "표 삭제", "remove", () =>
      this.editor.chain().focus().deleteTable().run(),
    );
    this.selectToken(
      "cellBackground",
      this.en ? "Cell background" : "셀 배경",
      this.en
        ? ["Gray", "Blue", "Green", "Yellow", "Pink"]
        : ["회색", "파랑", "초록", "노랑", "분홍"],
    );
    this.selectToken(
      "cellVertical",
      this.en ? "Vertical alignment" : "세로 정렬",
      this.en ? ["Top", "Middle", "Bottom"] : ["위", "가운데", "아래"],
    );
    this.selectToken(
      "tableBorder",
      this.en ? "Table border" : "표 테두리",
      this.en ? ["Bordered", "Borderless"] : ["테두리 있음", "테두리 없음"],
    );
  }
  update = () => {
    if (typeof this.context.showPopover !== "function") return;
    if (
      !this.editor.isEditable ||
      document.querySelector("dialog[open]") ||
      this.region.querySelector(".jwsoft-tiptap-popover:popover-open") ||
      !this.editor.view.dom.isConnected
    ) {
      if (this.context.matches(":popover-open")) this.context.hidePopover();
      return;
    }
    const { selection } = this.editor.state;
    const kind =
      selection instanceof NodeSelection && selection.node.type.name === "image"
        ? "image"
        : this.editor.isActive("table")
          ? "table"
          : !selection.empty && !(selection instanceof NodeSelection)
            ? "text"
            : "";
    if (!kind) {
      if (this.context.matches(":popover-open")) this.context.hidePopover();
      return;
    }
    if (this.contextKind !== kind) this.rebuildContext(kind);
    for (const item of this.contextButtons) item.button.disabled = !item.can();
    for (const select of this.context.querySelectorAll<HTMLSelectElement>(
      "select[data-category]",
    ))
      select.value =
        activeClassToken(
          this.editor,
          select.dataset.category as ClassTokenCategory,
        ) ?? "";
    if (!this.context.matches(":popover-open")) this.context.showPopover();
    const rect = this.editor.view.coordsAtPos(selection.from);
    const endRect = this.editor.view.coordsAtPos(selection.to);
    const width = window.visualViewport?.width ?? window.innerWidth;
    const height = window.visualViewport?.height ?? window.innerHeight;
    const minimumTop = Math.max(
      8,
      this.toolbar.getBoundingClientRect().bottom + 6,
    );
    const above = rect.top - this.context.offsetHeight - 10;
    this.context.style.left = `${Math.max(8, Math.min(rect.left, width - this.context.offsetWidth - 8))}px`;
    this.context.style.top = `${Math.max(8, Math.min(above >= minimumTop ? above : endRect.bottom + 8, height - this.context.offsetHeight - 8))}px`;
  };
  destroy() {
    this.context.remove();
  }
}
