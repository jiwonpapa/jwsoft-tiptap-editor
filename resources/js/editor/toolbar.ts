import { type DialogHandle } from "@/editor/dialog";
import { createLinkDialog } from "@/editor/linkDialog";
import { editorText } from "@/editor/locale";
import { createMediaDialog } from "@/editor/mediaDialog";
import { labelMenuAction, menuField } from "@/editor/menuControls";
import { createPopover } from "@/editor/popover";
import { installResponsiveInsert } from "@/editor/responsiveToolbar";
import { createSmartCardDialog } from "@/editor/smartCardDialog";
import { createTableDialog } from "@/editor/tableDialog";
import {
  canChangeIndentation,
  changeIndentation,
  createBlockSelect,
  createButton,
  createGroup,
  createTokenSelect,
  type UpdatableControl,
} from "@/editor/toolbarControls";
import {
  installAdditionalTools,
  installImageControls,
  installRovingKeyboard,
} from "@/editor/toolbarGroups";
import { type ToolbarOptions } from "@/editor/toolbarTypes";
export {
  normalizeToolbarProfile,
  TOOLBAR_PROFILES,
  type ToolbarProfile,
} from "@/editor/toolbarTypes";
export function createEditorToolbar(options: ToolbarOptions): HTMLElement {
  return new EditorToolbar(options).region;
}

class EditorToolbar {
  readonly region = document.createElement("div");
  private readonly toolbar = document.createElement("div");
  private readonly editor: ToolbarOptions["editor"];
  private readonly profile: ToolbarOptions["profile"];
  private readonly locale: string;
  private readonly controls: UpdatableControl[] = [];
  private readonly dialogs: DialogHandle[] = [];
  private readonly menus: ReturnType<typeof createPopover>[] = [];
  private inline!: HTMLElement;
  private insert!: HTMLElement;
  private history!: HTMLElement;
  private imageEditorControl: HTMLButtonElement | null = null;
  private stopResponsive: () => void = () => {};
  private t = (value: string) => editorText(this.locale, value);
  constructor(private readonly options: ToolbarOptions) {
    this.editor = options.editor;
    this.profile = options.profile;
    this.locale = options.locale ?? "ko";
    this.region.className = "jwsoft-tiptap-toolbar-region";
    this.toolbar.className = "jwsoft-tiptap-toolbar";
    this.toolbar.setAttribute("role", "toolbar");
    this.toolbar.setAttribute(
      "aria-label",
      `${this.profile} ${this.t("편집 도구")}`,
    );
    this.region.appendChild(this.toolbar);
    this.installTextTools();
    if (this.profile !== "minimal") {
      this.installLists();
      this.installParagraph();
    }
    this.installInsert();
    this.installHistory();
    this.installResponsive();
    this.installDialogEvents();
    this.installLifecycle();
  }
  private add = (group: HTMLElement, control: UpdatableControl) => {
    group.appendChild(control);
    this.controls.push(control);
  };
  private addGroup = (label: string) => {
    const group = createGroup(label);
    this.toolbar.appendChild(group);
    return group;
  };
  private menu = (label: string, icon: Parameters<typeof createPopover>[1]) => {
    const handle = createPopover(label, icon, {
      editor: this.editor,
      locale: this.locale,
      sheet: icon !== "more",
    });
    this.menus.push(handle);
    this.toolbar.append(handle.trigger);
    this.region.append(handle.panel);
    return handle;
  };
  private update = () => {
    for (const control of this.controls)
      control.__jwsoftUpdate?.(this.editor.isEditable);
    for (const handle of this.menus)
      handle.trigger.disabled = !this.editor.isEditable;
    this.toolbar.dispatchEvent(new Event("jwsoft-controls-updated"));
  };
  private installTextTools() {
    const block = this.addGroup(this.t("문단"));
    this.add(block, createBlockSelect(this.editor, this.locale));

    this.inline = this.addGroup(this.t("글자 서식"));
    this.add(
      this.inline,
      createButton({
        label: this.t("굵게"),
        title: this.t("굵게 (Ctrl/Command+B)"),
        run: () => void this.editor.chain().focus().toggleBold().run(),
        active: () => this.editor.isActive("bold"),
      }),
    );
    this.add(
      this.inline,
      createButton({
        label: this.t("기울임"),
        title: this.t("기울임 (Ctrl/Command+I)"),
        run: () => void this.editor.chain().focus().toggleItalic().run(),
        active: () => this.editor.isActive("italic"),
      }),
    );
    this.add(
      this.inline,
      createButton({
        label: this.t("밑줄"),
        title: this.t("밑줄 (Ctrl/Command+U)"),
        run: () => void this.editor.chain().focus().toggleUnderline().run(),
        active: () => this.editor.isActive("underline"),
      }),
    );
  }
  private installLists() {
    const lists = this.menu(this.locale === "en" ? "Lists" : "목록", "list");
    this.add(
      lists.panel,
      labelMenuAction(
        createButton({
          label: this.t("목록"),
          title: this.t("글머리 목록"),
          run: () => void this.editor.chain().focus().toggleBulletList().run(),
          active: () => this.editor.isActive("bulletList"),
        }),
      ),
    );
    this.add(
      lists.panel,
      labelMenuAction(
        createButton({
          label: this.t("번호"),
          title: this.t("번호 목록"),
          run: () => void this.editor.chain().focus().toggleOrderedList().run(),
          active: () => this.editor.isActive("orderedList"),
        }),
      ),
    );
    this.add(
      lists.panel,
      labelMenuAction(
        createButton({
          label: this.locale === "en" ? "Checklist" : "체크리스트",
          run: () =>
            void this.editor
              .chain()
              .focus()
              .toggleList("taskList", "taskItem")
              .run(),
          active: () => this.editor.isActive("taskList"),
        }),
      ),
    );
  }
  private installParagraph() {
    const paragraph = this.menu(this.t("문단 모양"), "paragraph");
    const layout = paragraph.panel;
    for (const [category, label] of [
      ["alignment", "정렬"],
      ["spacing", "줄 간격"],
      ["textSize", "문단 크기"],
    ] as const) {
      const select = createTokenSelect(
        this.editor,
        category,
        label,
        this.locale,
      );
      this.controls.push(select);
      layout.append(menuField(this.t(label), select));
    }
    this.add(
      layout,
      labelMenuAction(
        createButton({
          label: this.t("내어쓰기"),
          run: () => void changeIndentation(this.editor, -1),
          enabled: () => canChangeIndentation(this.editor, -1),
        }),
      ),
    );
    this.add(
      layout,
      labelMenuAction(
        createButton({
          label: this.t("들여쓰기"),
          run: () => void changeIndentation(this.editor, 1),
          enabled: () => canChangeIndentation(this.editor, 1),
        }),
      ),
    );
    this.add(
      layout,
      labelMenuAction(
        createButton({
          label: this.t("인용"),
          run: () => void this.editor.chain().focus().toggleBlockquote().run(),
          active: () => this.editor.isActive("blockquote"),
        }),
      ),
    );
  }
  private installInsert() {
    this.insert = this.addGroup(this.t("삽입"));
    const link = createButton({
      label: this.t("링크"),
      run: () => undefined,
      active: () => this.editor.isActive("link"),
    });
    this.add(this.insert, link);
    this.dialogs.push(createLinkDialog(this.editor, link, this.locale));

    this.imageEditorControl = installImageControls(
      this.options,
      this.insert,
      this.controls,
      this.dialogs,
      this.locale,
    );

    if (this.profile !== "minimal") {
      const table = createButton({ label: this.t("표"), run: () => undefined });
      this.add(this.insert, table);
      const media = this.options.mediaEmbed
        ? createButton({ label: this.t("동영상"), run: () => undefined })
        : null;
      if (media) this.add(this.insert, media);
      this.dialogs.push(createTableDialog(this.editor, table, this.locale));
      if (media) {
        this.dialogs.push(
          createMediaDialog(
            this.editor,
            media,
            this.options.mediaOptions,
            this.options.videoUpload,
            this.options.videoMaxSizeMb,
            this.locale,
          ),
        );
      }
      if (this.options.smartCards) {
        const smartCard = createButton({
          label: this.t("링크 카드"),
          run: () => undefined,
        });
        this.add(this.insert, smartCard);
        this.dialogs.push(
          createSmartCardDialog(this.editor, smartCard, this.locale),
        );
      }
      this.add(
        this.insert,
        createButton({
          label: this.t("구분선"),
          run: () => void this.editor.chain().focus().setHorizontalRule().run(),
        }),
      );
    }
  }
  private installHistory() {
    this.history = this.addGroup(this.t("기록"));
    this.add(
      this.history,
      createButton({
        label: this.t("실행취소"),
        title: this.t("실행취소 (Ctrl/Command+Z)"),
        run: () => void this.editor.chain().focus().undo().run(),
        enabled: () => this.editor.can().undo(),
      }),
    );

    this.toolbar.prepend(this.history);
    if (this.profile !== "minimal") {
      const more = this.menu(
        this.locale === "en" ? "More tools" : "도구 더보기",
        "more",
      );
      const formatting = installAdditionalTools(
        this.editor,
        this.region,
        this.toolbar,
        more.panel,
        this.locale,
        this.imageEditorControl,
      );
      this.inline.after(formatting.trigger);
    }
  }
  private installResponsive() {
    const insertMenu = this.menu(
      this.locale === "en" ? "Insert tools" : "삽입 도구",
      "insert",
    );
    this.stopResponsive = installResponsiveInsert(
      this.toolbar,
      this.insert,
      insertMenu,
    );
    this.add(
      this.history,
      createButton({
        label: this.t("다시실행"),
        title: this.t("다시실행 (Ctrl/Command+Shift+Z)"),
        run: () => void this.editor.chain().focus().redo().run(),
        enabled: () => this.editor.can().redo(),
      }),
    );
  }
  private installDialogEvents() {
    for (const dialog of this.dialogs) this.region.appendChild(dialog.element);
    for (const dialog of this.dialogs) {
      dialog.trigger.addEventListener("click", () => {
        for (const candidate of this.dialogs) {
          if (candidate !== dialog) candidate.close(false);
        }
      });
    }
  }
  private installLifecycle() {
    this.editor.on("transaction", this.update);
    this.editor.on("selectionUpdate", this.update);
    this.editor.on("update", this.update);
    this.editor.on("destroy", () => {
      this.editor.off("transaction", this.update);
      this.editor.off("selectionUpdate", this.update);
      this.editor.off("update", this.update);
    });
    installRovingKeyboard(this.toolbar);
    this.editor.on("destroy", () => {
      this.stopResponsive();
      for (const handle of this.menus) handle.destroy();
    });
    this.update();
  }
}
