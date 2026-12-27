import { editorIcon } from "@/editor/icons";
import { labelMenuAction } from "@/editor/menuControls";
import { writingButton as button } from "@/editor/writingButton";

export function installFullscreen(
  region: HTMLElement,
  more: HTMLElement,
  en: boolean,
) {
  let fullscreen = false,
    previousOverflow = "";
  const shell = () => region.closest<HTMLElement>(".jwsoft-tiptap-shell");
  const toggleFullscreen = () => {
    fullscreen = !fullscreen;
    shell()?.classList.toggle("jwsoft-editor-fullscreen", fullscreen);
    if (fullscreen) {
      previousOverflow = document.documentElement.style.overflow;
      document.documentElement.style.overflow = "hidden";
    } else document.documentElement.style.overflow = previousOverflow;
    full
      .querySelector(".jwsoft-icon")
      ?.replaceWith(editorIcon(fullscreen ? "exitFullscreen" : "fullscreen"));
    const label = fullscreen
      ? en
        ? "Exit fullscreen"
        : "전체화면 종료"
      : en
        ? "Fullscreen"
        : "전체화면";
    full.setAttribute("aria-label", label);
    full.title = label;
    full.dataset.tooltip = label;
    full.querySelector(".jwsoft-menu-text")!.textContent = label;
    full.setAttribute("aria-pressed", String(fullscreen));
  };
  const full = labelMenuAction(
    button(en ? "Fullscreen" : "전체화면", "fullscreen", toggleFullscreen),
  );
  full.setAttribute("aria-pressed", "false");
  more.append(full);
  const escapeFullscreen = (event: KeyboardEvent) => {
    if (
      event.key === "Escape" &&
      !event.defaultPrevented &&
      fullscreen &&
      !document.querySelector(
        "dialog[open], .jwsoft-tiptap-popover:popover-open",
      )
    )
      toggleFullscreen();
  };
  document.addEventListener("keydown", escapeFullscreen, true);

  return {
    full,
    destroy: () => {
      document.removeEventListener("keydown", escapeFullscreen, true);
      if (fullscreen)
        document.documentElement.style.overflow = previousOverflow;
    },
  };
}
