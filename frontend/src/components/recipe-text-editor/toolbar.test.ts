import { Editor } from "@tiptap/core";
import StarterKit from "@tiptap/starter-kit";
import Link from "@tiptap/extension-link";
import Placeholder from "@tiptap/extension-placeholder";
import { Markdown } from "tiptap-markdown";
import { afterEach, describe, expect, it } from "vitest";
import {
  TEXT_TOOLBAR_ACTIONS,
  activeLinkHref,
  applyTextLink,
  editorToMarkdown,
  isBubbleVisible,
  removeTextLink,
  runTextToolbarAction,
} from "./toolbar";

/**
 * Headless-редактор с той же конфигурацией расширений, что и в
 * RecipeTextEditor (H1 в схеме нет: только H2/H3).
 */
function createEditor(content: string): Editor {
  // прикрепляем к документу: hasFocus/события фокуса требуют живого DOM
  const host = document.createElement("div");
  document.body.appendChild(host);
  return new Editor({
    element: host,
    extensions: [
      StarterKit.configure({ heading: { levels: [2, 3] } }),
      Link.configure({ openOnClick: false, autolink: true }),
      Placeholder.configure({ placeholder: "Расскажите рецепт..." }),
      Markdown.configure({ html: false, breaks: false }),
    ],
    content,
  });
}

const createdEditors: { editor: Editor; host: HTMLElement }[] = [];

function trackedEditor(content: string): Editor {
  const editor = createEditor(content);
  createdEditors.push({
    editor,
    host: editor.options.element as HTMLElement,
  });
  return editor;
}

/** Выделяет весь текст документа. */
function selectAll(editor: Editor): void {
  editor.commands.setTextSelection({
    from: 1,
    to: editor.state.doc.content.size - 1,
  });
}

afterEach(() => {
  for (const { editor, host } of createdEditors) {
    editor.destroy();
    host.remove();
  }
  createdEditors.length = 0;
});

describe("тулбар текст-блока (кнопка -> команда -> markdown)", () => {
  it("список действий тулбара без H1 и ссылок", () => {
    expect(TEXT_TOOLBAR_ACTIONS.map((action) => action.id)).toEqual([
      "bold",
      "italic",
      "strike",
      "h2",
      "h3",
      "bulletList",
      "orderedList",
      "blockquote",
      "clearFormat",
    ]);
    expect(TEXT_TOOLBAR_ACTIONS.map((action) => action.label)).toEqual([
      "Ж",
      "K",
      "S",
      "H2",
      "H3",
      "•",
      "1.",
      "❝",
      "Сброс",
    ]);
  });

  it("Ж (bold): активное состояние и сериализация", () => {
    const editor = trackedEditor("слово");
    selectAll(editor);
    expect(runTextToolbarAction(editor, "bold")).toBe(true);
    expect(editor.isActive("bold")).toBe(true);
    expect(editorToMarkdown(editor)).toBe("**слово**");
  });

  it("K (italic) и S (strike)", () => {
    const italic = trackedEditor("слово");
    selectAll(italic);
    runTextToolbarAction(italic, "italic");
    expect(italic.isActive("italic")).toBe(true);
    expect(editorToMarkdown(italic)).toBe("*слово*");

    const strike = trackedEditor("слово");
    selectAll(strike);
    runTextToolbarAction(strike, "strike");
    expect(strike.isActive("strike")).toBe(true);
    expect(editorToMarkdown(strike)).toBe("~~слово~~");
  });

  it("H2/H3: заголовки, H1 в схеме нет", () => {
    const h2 = trackedEditor("слово");
    selectAll(h2);
    runTextToolbarAction(h2, "h2");
    expect(h2.isActive("heading", { level: 2 })).toBe(true);
    expect(editorToMarkdown(h2)).toBe("## слово");

    const h3 = trackedEditor("слово");
    selectAll(h3);
    runTextToolbarAction(h3, "h3");
    expect(h3.isActive("heading", { level: 3 })).toBe(true);
    expect(editorToMarkdown(h3)).toBe("### слово");

    // H1 запрещён: уровня 1 нет в схеме (у страницы есть свой title)
    const h1Attempt = trackedEditor("слово");
    selectAll(h1Attempt);
    const applied = h1Attempt.commands.toggleHeading({ level: 1 });
    expect(applied).toBe(false);
    expect(h1Attempt.isActive("heading", { level: 1 })).toBe(false);
    expect(editorToMarkdown(h1Attempt)).toBe("слово");
  });

  it("списки и цитата", () => {
    const bullets = trackedEditor("слово");
    selectAll(bullets);
    runTextToolbarAction(bullets, "bulletList");
    expect(bullets.isActive("bulletList")).toBe(true);
    // prosemirror-markdown нормализует маркер в "*": это валидный markdown
    expect(editorToMarkdown(bullets)).toBe("* слово");

    const ordered = trackedEditor("слово");
    selectAll(ordered);
    runTextToolbarAction(ordered, "orderedList");
    expect(ordered.isActive("orderedList")).toBe(true);
    expect(editorToMarkdown(ordered)).toBe("1. слово");

    const quote = trackedEditor("слово");
    selectAll(quote);
    runTextToolbarAction(quote, "blockquote");
    expect(quote.isActive("blockquote")).toBe(true);
    expect(editorToMarkdown(quote)).toBe("> слово");
  });

  it("Сброс снимает форматы и типы блоков", () => {
    const bold = trackedEditor("слово");
    selectAll(bold);
    runTextToolbarAction(bold, "bold");
    expect(editorToMarkdown(bold)).toBe("**слово**");
    runTextToolbarAction(bold, "clearFormat");
    expect(bold.isActive("bold")).toBe(false);
    expect(editorToMarkdown(bold)).toBe("слово");

    const heading = trackedEditor("слово");
    selectAll(heading);
    runTextToolbarAction(heading, "h2");
    runTextToolbarAction(heading, "clearFormat");
    expect(heading.isActive("heading")).toBe(false);
    expect(editorToMarkdown(heading)).toBe("слово");
  });

  it("повторное нажатие переключает формат (toggle)", () => {
    const editor = trackedEditor("слово");
    selectAll(editor);
    runTextToolbarAction(editor, "bold");
    runTextToolbarAction(editor, "bold");
    expect(editor.isActive("bold")).toBe(false);
    expect(editorToMarkdown(editor)).toBe("слово");
  });

  it("жирный в заголовке сериализуется без потерь (регрессия сериализатора)", () => {
    const flow = trackedEditor("Шаг");
    selectAll(flow);
    runTextToolbarAction(flow, "h2");
    runTextToolbarAction(flow, "bold");
    expect(flow.getHTML()).toContain("<h2><strong>");
    expect(editorToMarkdown(flow)).toBe("## **Шаг**");

    // Prefill markdown с жирным в заголовке: round-trip без порчи текста
    const prefill = trackedEditor("## Слово **жирное**");
    expect(editorToMarkdown(prefill)).toBe("## Слово **жирное**");
    const fullBold = trackedEditor("## **слово**");
    expect(editorToMarkdown(fullBold)).toBe("## **слово**");
  });
});

describe("ссылки (инлайн-инпут URL)", () => {
  it("ссылка на выделенном тексте", () => {
    const editor = trackedEditor("слово");
    selectAll(editor);
    expect(applyTextLink(editor, "https://example.com/source")).toBe(true);
    expect(editor.isActive("link")).toBe(true);
    expect(activeLinkHref(editor)).toBe("https://example.com/source");
    expect(editorToMarkdown(editor)).toBe(
      "[слово](https://example.com/source)",
    );
  });

  it("ссылка без выделения вставляет URL как текст со ссылкой", () => {
    const editor = trackedEditor("");
    expect(applyTextLink(editor, "https://example.com")).toBe(true);
    expect(editor.isActive("link")).toBe(true);
    expect(editorToMarkdown(editor)).toBe(
      "[https://example.com](https://example.com)",
    );
  });

  it("не-https отклоняется", () => {
    const editor = trackedEditor("слово");
    selectAll(editor);
    expect(applyTextLink(editor, "http://example.com")).toBe(false);
    expect(applyTextLink(editor, "не ссылка")).toBe(false);
    expect(editor.isActive("link")).toBe(false);
    expect(editorToMarkdown(editor)).toBe("слово");
  });

  it("убрать ссылку", () => {
    const editor = trackedEditor("слово");
    selectAll(editor);
    applyTextLink(editor, "https://example.com");
    expect(removeTextLink(editor)).toBe(true);
    expect(editor.isActive("link")).toBe(false);
    expect(editorToMarkdown(editor)).toBe("слово");
  });
});

describe("editorToMarkdown (isEmpty-валидация и round-trip)", () => {
  it("пустой редактор -> «» (валидация «нет пустышек»)", () => {
    const empty = trackedEditor("");
    expect(empty.isEmpty).toBe(true);
    expect(editorToMarkdown(empty)).toBe("");
  });

  it("непустой редактор -> markdown", () => {
    const editor = trackedEditor("Жарить блины");
    expect(editor.isEmpty).toBe(false);
    expect(editorToMarkdown(editor)).toBe("Жарить блины");
  });

  it("prefill markdown -> содержимое -> тот же markdown (round-trip)", () => {
    const markdown =
      "## Шаг 1\n\nЖарим **лук** и *морковь*.\n\n- пункт\n\n> цитата";
    const editor = trackedEditor(markdown);
    // маркер списка нормализуется в "*": семантика та же
    expect(editorToMarkdown(editor)).toBe(
      markdown.replace("- пункт", "* пункт"),
    );
  });

  it("старые рецепты с простым текстом -> обычные абзацы без H1", () => {
    const editor = trackedEditor("Отварите картофель.\n\nНарежьте кубиками.");
    expect(editor.getHTML()).toContain("<p>");
    expect(editor.getHTML()).not.toContain("<h1>");
    expect(editorToMarkdown(editor)).toBe(
      "Отварите картофель.\n\nНарежьте кубиками.",
    );
    // одиночный перевод строки: это soft break одного абзаца (CommonMark)
    const softBreak = trackedEditor("Отварите картофель.\nНарежьте кубиками.");
    expect(editorToMarkdown(softBreak)).toBe(
      "Отварите картофель. Нарежьте кубиками.",
    );
  });

  it("bold с пробелами на краях выделения: ограничители выталкиваются", () => {
    // замыкающий пробел markdown-парсинг обрезает, поэтому края: в середине
    const editor = trackedEditor("Один два три");
    editor.commands.setTextSelection({ from: 5, to: 10 });
    runTextToolbarAction(editor, "bold");
    expect(editorToMarkdown(editor)).toBe("Один **два** три");
  });
});

describe("видимость булбла (isBubbleVisible, по editor-событиям)", () => {
  /**
   * Реальный headless-редактор: фокус (FocusEvent: jsdom не диспатчит
   * его на .focus()) + смена выделения, как в UI.
   */
  function visibilityOf(editor: Editor, linkOpen = false): boolean {
    return isBubbleVisible(editor.view, editor.state, linkOpen);
  }

  function focusEditor(editor: Editor): void {
    // jsdom: .focus() ставит activeElement, но не диспатчит событие PM -
    // дублируем FocusEvent, который слушает view.
    editor.view.dom.focus({ preventScroll: true });
    editor.view.dom.dispatchEvent(new FocusEvent("focus"));
  }

  it("пустое выделение в сфокусированном редакторе: скрыт", () => {
    const editor = trackedEditor("Жарим лук");
    focusEditor(editor);
    editor.commands.setTextSelection(1);
    expect(editor.view.hasFocus()).toBe(true);
    expect(visibilityOf(editor)).toBe(false);
    editor.destroy();
  });

  it("непустое выделение: виден (булбл всплывает)", () => {
    const editor = trackedEditor("Жарим лук");
    focusEditor(editor);
    editor.commands.selectAll();
    expect(visibilityOf(editor)).toBe(true);
    editor.destroy();
  });

  it("режим правки ссылки держит булбл даже с пустым выделением", () => {
    const editor = trackedEditor("Жарим лук");
    focusEditor(editor);
    editor.commands.setTextSelection(1);
    expect(visibilityOf(editor, true)).toBe(true);
    editor.destroy();
  });

  it("без фокуса: скрыт (клик мимо редактора)", () => {
    const editor = trackedEditor("Жарим лук");
    editor.commands.selectAll();
    // в jsdom фокус не ставился: hasFocus false
    expect(visibilityOf(editor)).toBe(false);
    expect(visibilityOf(editor, true)).toBe(true);
    editor.destroy();
  });
});
