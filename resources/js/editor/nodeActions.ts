import type { Editor } from "@tiptap/core";
import { createElement, GripVertical, Trash2 } from "lucide";

interface ActionLabels {
  select: string;
  remove: string;
  group?: string;
}

/** Node size is read at click time, after any document transaction. */
export function createNodeActions(
  editor: Editor,
  getPos: () => number | undefined,
  getSize: () => number,
  labels: ActionLabels,
): HTMLDivElement {
  const actions = document.createElement("div");
  actions.className = "jwsoft-media-actions";
  if (labels.group) {
    actions.setAttribute("role", "group");
    actions.setAttribute("aria-label", labels.group);
  }
  for (const [label, icon, remove] of [
    [labels.select, GripVertical, false],
    [labels.remove, Trash2, true],
  ] as const) {
    const button = document.createElement("button");
    button.type = "button";
    button.draggable = !remove;
    button.setAttribute("aria-label", label);
    button.title = label;
    button.append(
      createElement(icon, { width: 18, height: 18, "aria-hidden": "true" }),
    );
    button.addEventListener("click", () => {
      const pos = getPos();
      if (editor.isDestroyed || !editor.isEditable || typeof pos !== "number")
        return;
      if (remove)
        editor.commands.deleteRange({ from: pos, to: pos + getSize() });
      else editor.commands.setNodeSelection(pos);
      editor.commands.focus();
    });
    actions.append(button);
  }
  return actions;
}
