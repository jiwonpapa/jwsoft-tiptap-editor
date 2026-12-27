import { createDialog, type DialogHandle } from "@/editor/dialog";
import { formError, formField } from "@/editor/dialogFields";
import { editorText } from "@/editor/locale";
import type { Editor } from "@tiptap/core";

export function createTableDialog(
  editor: Editor,
  trigger: HTMLButtonElement,
  locale: string,
): DialogHandle {
  const form = document.createElement("form");
  form.className = "jwsoft-tiptap-dialog-form";
  const rows = document.createElement("input");
  rows.type = "number";
  rows.min = "1";
  rows.max = "20";
  rows.value = "3";
  const columns = document.createElement("input");
  columns.type = "number";
  columns.min = "1";
  columns.max = "20";
  columns.value = "3";
  const error = formError();
  const apply = document.createElement("button");
  apply.type = "submit";
  apply.className = "jwsoft-tiptap-dialog-primary";
  apply.textContent = editorText(locale, "표 삽입");
  form.append(
    formField(editorText(locale, "행"), rows),
    formField(editorText(locale, "열"), columns),
    error,
    apply,
  );
  const handle = createDialog({
    editor,
    title: editorText(locale, "표 만들기"),
    trigger,
    content: form,
    locale,
  });
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const rowCount = Number(rows.value);
    const columnCount = Number(columns.value);
    if (
      !Number.isInteger(rowCount) ||
      !Number.isInteger(columnCount) ||
      rowCount < 1 ||
      columnCount < 1 ||
      rowCount > 20 ||
      columnCount > 20
    ) {
      error.textContent = editorText(
        locale,
        "행과 열은 각각 1~20 사이여야 합니다.",
      );
      error.hidden = false;
      return;
    }
    editor
      .chain()
      .focus()
      .insertTable({ rows: rowCount, cols: columnCount, withHeaderRow: true })
      .setClassToken("table", "jw-table")
      .run();
    handle.close();
  });
  return handle;
}
