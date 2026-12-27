import type { Node as ProseMirrorNode } from "@tiptap/pm/model";
import type {
  Editor,
  NodeViewRenderer,
  NodeViewRendererProps,
} from "@tiptap/core";
import { NodeSelection } from "@tiptap/pm/state";
import { normalizeClassTokens } from "@/editor/classTokens";

function createResizeHandle(): HTMLButtonElement {
  const handle = document.createElement("button");
  handle.type = "button";
  handle.className = "jwsoft-image-resize";
  handle.contentEditable = "false";
  handle.setAttribute("role", "slider");
  handle.setAttribute(
    "aria-label",
    window.G7Core?.locale?.current?.() === "en"
      ? "Image width"
      : "이미지 너비 조절",
  );
  handle.setAttribute("aria-valuemin", "10");
  handle.setAttribute("aria-valuemax", "100");
  return handle;
}

function installImageInteractions(
  editor: Editor,
  dom: HTMLElement,
  handle: HTMLButtonElement,
  getPosition: () => number | undefined,
): () => void {
  const select = (event: MouseEvent) => {
    if (!editor.isEditable || event.target === handle) return;
    const position = getPosition();
    if (typeof position !== "number" || editor.isDestroyed) return;
    event.preventDefault();
    event.stopPropagation();
    editor.view.dispatch(
      editor.state.tr.setSelection(
        NodeSelection.create(editor.state.doc, position),
      ),
    );
    editor.view.focus();
  };
  const editableChanged = () => (handle.disabled = !editor.isEditable);
  dom.addEventListener("click", select);
  editor.on("update", editableChanged);
  return () => {
    dom.removeEventListener("click", select);
    editor.off("update", editableChanged);
  };
}

export const resizableImageView: NodeViewRenderer = (props) =>
  new ResizableImageView(props);

class ResizableImageView {
  private current: ProseMirrorNode;
  readonly dom = document.createElement("figure");
  private readonly image = document.createElement("img");
  private readonly caption = document.createElement("figcaption");
  private readonly handle = createResizeHandle();
  private startX = 0;
  private startWidth = 0;
  private parentWidth = 0;
  private percent = 100;
  private dragging = false;
  private selected = false;
  private readonly editor: Editor;
  private readonly getPos: NodeViewRendererProps["getPos"];
  private readonly removeImageInteractions: () => void;
  constructor({ node, editor, getPos }: NodeViewRendererProps) {
    this.current = node;
    this.editor = editor;
    this.getPos = getPos;
    this.dom.append(this.image, this.caption, this.handle);
    this.handle.addEventListener("pointerdown", (event) => {
      if (!this.editor.isEditable || event.button !== 0) return;
      event.preventDefault();
      event.stopPropagation();
      this.startX = event.clientX;
      this.startWidth = this.dom.getBoundingClientRect().width;
      const parent = this.dom.parentElement;
      const style = parent ? getComputedStyle(parent) : null;
      this.parentWidth =
        (parent?.clientWidth ?? this.startWidth) -
        parseFloat(style?.paddingLeft ?? "0") -
        parseFloat(style?.paddingRight ?? "0");
      if (this.parentWidth <= 0) return;
      this.dragging = true;
      document.addEventListener("pointermove", this.move);
      document.addEventListener("pointerup", this.end);
      document.addEventListener("pointercancel", this.cancel);
    });
    this.handle.addEventListener("keydown", (event) => {
      if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key))
        return;
      event.preventDefault();
      event.stopPropagation();
      this.percent =
        event.key === "Home"
          ? 10
          : event.key === "End"
            ? 100
            : Math.min(
                100,
                Math.max(
                  10,
                  this.percent + (event.key === "ArrowRight" ? 5 : -5),
                ),
              );
      this.commit();
    });
    this.removeImageInteractions = installImageInteractions(
      this.editor,
      this.dom,
      this.handle,
      this.getPos,
    );
    this.render();
  }
  private render = () => {
    const tokens = normalizeClassTokens(this.current.attrs.jwClassTokens);
    this.dom.className = `${tokens} jwsoft-image-node${this.selected ? " ProseMirror-selectednode" : ""}`;
    this.image.src = String(this.current.attrs.src ?? "");
    this.image.alt = String(this.current.attrs.alt ?? "");
    if (this.current.attrs.title)
      this.image.title = String(this.current.attrs.title);
    else this.image.removeAttribute("title");
    this.caption.textContent = String(this.current.attrs.caption ?? "");
    this.caption.hidden = !this.caption.textContent;
    this.percent = Number(/jw-image-size-(\d+)/.exec(tokens)?.[1] ?? 100);
    this.handle.setAttribute("aria-valuenow", String(this.percent));
    this.handle.setAttribute("aria-valuetext", `${this.percent}%`);
    this.handle.disabled = !this.editor.isEditable;
  };
  private commit = () => {
    const pos = this.getPos();
    if (
      typeof pos !== "number" ||
      !this.editor.isEditable ||
      this.editor.isDestroyed
    )
      return;
    const tokens = normalizeClassTokens(this.current.attrs.jwClassTokens)
      .split(/\s+/)
      .filter((token) => token && !token.startsWith("jw-image-size-"));
    if (!tokens.includes("jw-image")) tokens.push("jw-image");
    if (!tokens.some((token) => token.startsWith("jw-image-align-")))
      tokens.push("jw-image-align-center");
    tokens.push(`jw-image-size-${this.percent}`);
    this.editor.view.dispatch(
      this.editor.state.tr.setNodeMarkup(pos, undefined, {
        ...this.current.attrs,
        jwClassTokens: normalizeClassTokens(tokens.join(" ")),
      }),
    );
  };
  private move = (event: PointerEvent) => {
    if (!this.dragging) return;
    this.percent = Math.min(
      100,
      Math.max(
        10,
        Math.round(
          ((this.startWidth + event.clientX - this.startX) / this.parentWidth) *
            20,
        ) * 5,
      ),
    );
    this.dom.style.width = `${this.percent}%`;
    this.handle.setAttribute("aria-valuenow", String(this.percent));
    this.handle.setAttribute("aria-valuetext", `${this.percent}%`);
  };
  private end = () => {
    if (!this.dragging) return;
    this.dragging = false;
    this.commit();
    this.dom.style.removeProperty("width");
    if (!this.dom.getAttribute("style")) this.dom.removeAttribute("style");
    document.removeEventListener("pointermove", this.move);
    document.removeEventListener("pointerup", this.end);
    document.removeEventListener("pointercancel", this.cancel);
  };
  private cancel = () => {
    this.dragging = false;
    this.dom.style.removeProperty("width");
    if (!this.dom.getAttribute("style")) this.dom.removeAttribute("style");
    document.removeEventListener("pointermove", this.move);
    document.removeEventListener("pointerup", this.end);
    document.removeEventListener("pointercancel", this.cancel);
  };
  update(next: ProseMirrorNode) {
    if (next.type !== this.current.type) return false;
    this.current = next;
    this.render();
    return true;
  }
  selectNode() {
    this.selected = true;
    this.dom.classList.add("ProseMirror-selectednode");
  }
  deselectNode() {
    this.selected = false;
    this.dom.classList.remove("ProseMirror-selectednode");
  }
  stopEvent = (event: Event) => event.target === this.handle;
  ignoreMutation = () => true;
  destroy() {
    this.cancel();
    this.removeImageInteractions();
  }
}
