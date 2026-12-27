import type { EditorProps } from "@tiptap/pm/view";
import type { ClipboardOptions } from "@/editor/clipboard";

export function enterMediaUrl(
  callback: ClipboardOptions["onPlainUrlPasted"],
): NonNullable<EditorProps["handleKeyDown"]> {
  return (view, event) => {
    if (
      event.key !== "Enter" ||
      event.shiftKey ||
      event.ctrlKey ||
      event.metaKey ||
      event.altKey ||
      event.isComposing ||
      view.composing ||
      !callback
    )
      return false;
    const { selection } = view.state;
    const paragraph = selection.$from.parent;
    const url = paragraph.textContent;
    if (
      !selection.empty ||
      paragraph.type.name !== "paragraph" ||
      selection.$from.parentOffset !== paragraph.content.size ||
      !url ||
      /\s/u.test(url) ||
      selection.$from.marks().some((mark) => mark.type.name === "code")
    )
      return false;
    if (!callback(url, selection.$from.start(), selection.$from.end()))
      return false;
    event.preventDefault();
    return true;
  };
}
