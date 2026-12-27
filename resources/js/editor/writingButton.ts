import { editorIcon, type EditorIcon } from "@/editor/icons";
export const writingButton = (
  label: string,
  icon: EditorIcon,
  run: () => void,
) => {
  const element = document.createElement("button");
  element.type = "button";
  element.className = "jwsoft-tiptap-tool";
  element.title = label;
  element.setAttribute("aria-label", label);
  element.dataset.tooltip = label;
  element.append(editorIcon(icon));
  element.addEventListener("mousedown", (event) => event.preventDefault());
  element.addEventListener("click", run);
  return element;
};
