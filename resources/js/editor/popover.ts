import type { Editor } from "@tiptap/core";
import type { SelectionBookmark, Transaction } from "@tiptap/pm/state";
import { editorIcon, type EditorIcon } from "@/editor/icons";

let sequence = 0;

interface PopoverOptions {
  editor?: Editor;
  locale?: string;
  sheet?: boolean;
}

function popoverElements(
  label: string,
  icon: EditorIcon,
  options: PopoverOptions,
) {
  const trigger = document.createElement("button");
  trigger.type = "button";
  trigger.className = "jwsoft-tiptap-tool";
  trigger.setAttribute("aria-label", label);
  trigger.title = label;
  trigger.dataset.tooltip = label;
  trigger.append(editorIcon(icon));
  const panel = document.createElement("dialog");
  panel.className = "jwsoft-tiptap-popover";
  panel.popover = "auto";
  panel.setAttribute("role", "dialog");
  panel.setAttribute("aria-label", label);
  panel.id = `jwsoft-menu-${++sequence}`;
  trigger.setAttribute("aria-controls", panel.id);
  trigger.setAttribute("aria-haspopup", "dialog");
  trigger.setAttribute("aria-expanded", "false");
  const header = document.createElement("header");
  header.className = "jwsoft-popover-header";
  const heading = document.createElement("span");
  heading.textContent = label;
  const dismiss = document.createElement("button");
  dismiss.type = "button";
  dismiss.className = "jwsoft-tiptap-tool jwsoft-popover-close";
  dismiss.setAttribute(
    "aria-label",
    options.locale === "en" ? "Close" : "닫기",
  );
  dismiss.append(editorIcon("close"));
  header.append(heading, dismiss);
  panel.append(header);

  return { trigger, panel, header, heading, dismiss };
}

export function createPopover(
  label: string,
  icon: EditorIcon = "more",
  options: PopoverOptions = {},
) {
  return new EditorPopover(label, icon, options);
}

class EditorPopover {
  private readonly ui: ReturnType<typeof popoverElements>;
  private bookmark: SelectionBookmark | null = null;
  private opened = false;
  private sheet = false;
  private lockedOverflow: string | null = null;
  private readonly editor: Editor | undefined;
  constructor(
    label: string,
    icon: EditorIcon,
    private readonly options: PopoverOptions,
  ) {
    this.ui = popoverElements(label, icon, options);
    this.editor = options.editor;
    this.installTriggers();
    this.installSelectionEvents();
    this.installPanelNavigation();
    this.editor?.on("transaction", this.mapBookmark);
    document.addEventListener("jwsoft-menu-opening", this.anotherMenu);
    document.addEventListener("keydown", this.escape, true);
    window.addEventListener("resize", this.position);
    window.addEventListener("scroll", this.position, true);
    window.visualViewport?.addEventListener("resize", this.position);
    window.visualViewport?.addEventListener("scroll", this.position);
  }
  get trigger() {
    return this.ui.trigger;
  }
  get panel() {
    return this.ui.panel;
  }
  private isOpen = () =>
    this.ui.panel.open ||
    (typeof this.ui.panel.showPopover === "function" &&
      this.ui.panel.matches(":popover-open"));
  private restoreSelection = () => {
    if (!this.bookmark || !this.editor || this.editor.isDestroyed) return;
    try {
      const selection = this.bookmark.resolve(this.editor.state.doc);
      if (!selection.eq(this.editor.state.selection))
        this.editor.view.dispatch(this.editor.state.tr.setSelection(selection));
    } catch {
      /* A transaction may have removed the original selection. */
    }
  };
  private closed = () => {
    this.opened = false;
    this.bookmark = null;
    if (this.lockedOverflow !== null) {
      document.documentElement.style.overflow = this.lockedOverflow;
      this.lockedOverflow = null;
    }
    this.ui.trigger.setAttribute("aria-expanded", "false");
  };
  close = (focus: "trigger" | "editor" | false = false) => {
    if (!this.opened && !this.isOpen()) return;
    if (this.ui.panel.open) this.ui.panel.close();
    else if (this.isOpen()) this.ui.panel.hidePopover();
    this.closed();
    if (focus === "trigger" && this.ui.trigger.isConnected)
      this.ui.trigger.focus();
    if (focus === "editor" && this.editor && !this.editor.isDestroyed)
      this.editor.view.focus();
  };
  private position = () => {
    if (!this.isOpen()) return;
    const rect = this.ui.trigger.getBoundingClientRect();
    const viewport = window.visualViewport;
    const width = viewport?.width ?? window.innerWidth;
    const height = viewport?.height ?? window.innerHeight;
    const left = viewport?.offsetLeft ?? 0;
    const top = viewport?.offsetTop ?? 0;
    this.ui.panel.style.width = this.sheet ? `${width - 16}px` : "";
    this.ui.panel.style.maxHeight = `${Math.max(80, Math.min(this.sheet ? 640 : 720, height - 24))}px`;
    this.ui.panel.style.left = `${this.sheet ? left + 8 : Math.max(left + 8, Math.min(rect.left, left + width - this.ui.panel.offsetWidth - 8))}px`;
    const below = rect.bottom + 6;
    const above = rect.top - this.ui.panel.offsetHeight - 6;
    const candidate =
      below + this.ui.panel.offsetHeight <= top + height - 8 ? below : above;
    this.ui.panel.style.top = `${this.sheet ? Math.max(top + 8, top + height - this.ui.panel.offsetHeight - 8) : Math.max(top + 8, Math.min(candidate, top + height - this.ui.panel.offsetHeight - 8))}px`;
  };
  private availableControls = () =>
    [
      ...this.ui.panel.querySelectorAll<HTMLElement>(
        "button:not(:disabled), select:not(:disabled), input:not(:disabled)",
      ),
    ].filter(
      (element) =>
        !element.closest("[hidden]") && element.getClientRects().length > 0,
    );
  open = () => {
    if (this.ui.trigger.disabled || this.editor?.isDestroyed || this.isOpen())
      return;
    document.dispatchEvent(
      new CustomEvent("jwsoft-menu-opening", { detail: this.ui.panel }),
    );
    this.bookmark = this.editor?.state.selection.getBookmark() ?? null;
    this.sheet =
      this.options.sheet !== false &&
      (window.visualViewport?.width ?? window.innerWidth) <= 640;
    this.ui.panel.dataset.presentation = this.sheet ? "sheet" : "popover";
    this.opened = true;
    if (this.sheet || typeof this.ui.panel.showPopover !== "function") {
      this.lockedOverflow = document.documentElement.style.overflow;
      document.documentElement.style.overflow = "hidden";
      this.ui.panel.setAttribute("aria-modal", "true");
      this.ui.panel.showModal();
    } else {
      this.ui.panel.setAttribute("aria-modal", "false");
      this.ui.panel.showPopover();
    }
    this.ui.trigger.setAttribute("aria-expanded", "true");
    this.position();
    (
      this.availableControls().find((control) => control !== this.ui.dismiss) ??
      this.ui.dismiss
    ).focus({ preventScroll: true });
  };
  private escape = (event: KeyboardEvent) => {
    if (event.key === "Escape" && this.isOpen()) {
      event.preventDefault();
      this.close("trigger");
    }
  };
  private anotherMenu = (event: Event) => {
    if ((event as CustomEvent).detail !== this.ui.panel) this.close(false);
  };
  private mapBookmark = ({ transaction }: { transaction: Transaction }) => {
    if (this.opened && this.bookmark)
      this.bookmark = this.bookmark.map(transaction.mapping);
  };
  private installTriggers() {
    this.ui.trigger.addEventListener("click", () =>
      this.isOpen() ? this.close("trigger") : this.open(),
    );
    this.ui.trigger.addEventListener("keydown", (event) => {
      if (event.key !== "ArrowDown") return;
      event.preventDefault();
      this.open();
    });
    this.ui.dismiss.addEventListener("click", () => this.close("trigger"));
    this.ui.panel.addEventListener("cancel", (event) => {
      event.preventDefault();
      this.close("trigger");
    });
    this.ui.panel.addEventListener("close", () => {
      if (!this.isOpen()) this.closed();
    });
    this.ui.panel.addEventListener("toggle", () => {
      if (this.isOpen()) this.ui.trigger.setAttribute("aria-expanded", "true");
      else this.closed();
    });
  }
  private installSelectionEvents() {
    this.ui.panel.addEventListener(
      "click",
      (event) => {
        if (!(event.target instanceof Element)) return;
        const command = event.target.closest<HTMLElement>(
          "[data-editor-command]",
        );
        if (!command) return;
        this.restoreSelection();
        // Close the parent before opening an input dialog; never stack two modals.
        if (command.getAttribute("aria-haspopup") === "dialog")
          this.close(false);
      },
      true,
    );
    this.ui.panel.addEventListener(
      "change",
      (event) => {
        const target = event.target;
        const value = target instanceof HTMLSelectElement ? target.value : null;
        this.restoreSelection();
        if (target instanceof HTMLSelectElement && value !== null)
          target.value = value;
      },
      true,
    );
    this.ui.panel.addEventListener("change", (event) => {
      if (this.isOpen() && event.target instanceof HTMLElement)
        event.target.focus({ preventScroll: true });
    });
  }
  private installPanelNavigation() {
    this.ui.panel.addEventListener("click", (event) => {
      if (!(event.target instanceof Element)) return;
      if (event.target.closest("[data-editor-command]")) this.close("editor");
      if (event.target === this.ui.panel && this.ui.panel.open) {
        const rect = this.ui.panel.getBoundingClientRect();
        if (
          event.clientX < rect.left ||
          event.clientX > rect.right ||
          event.clientY < rect.top ||
          event.clientY > rect.bottom
        )
          this.close("trigger");
      }
    });
    this.ui.panel.addEventListener("keydown", (event) => {
      if (event.key === "Tab" && this.ui.panel.open) {
        const controls = this.availableControls();
        const first = controls[0],
          last = controls[controls.length - 1];
        if (event.shiftKey && document.activeElement === first) {
          event.preventDefault();
          last?.focus();
        } else if (!event.shiftKey && document.activeElement === last) {
          event.preventDefault();
          first?.focus();
        }
        return;
      }
      if (
        !(event.target instanceof HTMLButtonElement) ||
        !["ArrowUp", "ArrowDown", "Home", "End"].includes(event.key)
      )
        return;
      const controls = this.availableControls();
      const current = controls.indexOf(event.target);
      if (!controls.length || current < 0) return;
      event.preventDefault();
      const next =
        event.key === "Home"
          ? 0
          : event.key === "End"
            ? controls.length - 1
            : (current +
                (event.key === "ArrowDown" ? 1 : -1) +
                controls.length) %
              controls.length;
      controls[next].focus();
    });
  }
  destroy = () => {
    this.close(false);
    this.editor?.off("transaction", this.mapBookmark);
    document.removeEventListener("jwsoft-menu-opening", this.anotherMenu);
    document.removeEventListener("keydown", this.escape, true);
    window.removeEventListener("resize", this.position);
    window.removeEventListener("scroll", this.position, true);
    window.visualViewport?.removeEventListener("resize", this.position);
    window.visualViewport?.removeEventListener("scroll", this.position);
    this.ui.panel.remove();
  };
}
