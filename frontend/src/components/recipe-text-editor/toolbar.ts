/**
 * Тулбар WYSIWYG-редактора текст-блока (методика VC.ru): юзер печатает
 * обычный текст, выделяет его и жмёт кнопки: символы разметки не
 * показывает и не вводит. Контент сериализуется в markdown и уходит
 * в payload блока {kind:"text", text}. H1 запрещён (у страницы рецепта
 * есть title): в тулбаре только H2/H3.
 */
import type { Editor, Node as ProseMirrorNode } from "@tiptap/core";
import {
  MarkdownSerializerState,
  defaultMarkdownSerializer,
} from "prosemirror-markdown";
import { isHttpsUrl } from "../../utils/recipe-blocks";

/** Спецификация сериализации маркера (формат prosemirror-markdown). */
interface MarkSerializerSpec {
  open:
    | string
    | ((
        state: unknown,
        mark: { attrs: Record<string, unknown> },
        parent: unknown,
        index: number,
      ) => string);
  close:
    | string
    | ((
        state: unknown,
        mark: { attrs: Record<string, unknown> },
        parent: unknown,
        index: number,
      ) => string);
  mixable?: boolean;
  expelEnclosingWhitespace?: boolean;
}

/**
 * Состояние сериализатора prosemirror-markdown. Публичные типы пакета
 * описывают класс некорректно (конструктор без параметров, `out` не
 * экспортирован, `Node` коллизирует с DOM): работаем через локальный
 * контракт, как это делает и сам tiptap-markdown.
 */
interface SerializerState {
  renderContent: (parent: ProseMirrorNode) => void;
  out: string;
}

type SerializerStateConstructor = new (
  nodes: Record<string, unknown>,
  marks: Record<string, MarkSerializerSpec>,
  options: { hardBreakNodeName: string },
) => SerializerState;

/** Действия тулбара (кнопка -> команда редактора). */
export type TextToolbarActionId =
  | "bold"
  | "italic"
  | "strike"
  | "h2"
  | "h3"
  | "bulletList"
  | "orderedList"
  | "blockquote"
  | "clearFormat";

export interface TextToolbarAction {
  id: TextToolbarActionId;
  /** Подпись на кнопке (иконка-глиф, как на VC.ru). */
  label: string;
  /** Подсказка (title/aria-label). */
  title: string;
}

/** Кнопки тулбара в порядке следования. */
export const TEXT_TOOLBAR_ACTIONS: readonly TextToolbarAction[] = [
  { id: "bold", label: "Ж", title: "Жирный" },
  { id: "italic", label: "K", title: "Курсив" },
  { id: "strike", label: "S", title: "Зачёркнутый" },
  { id: "h2", label: "H2", title: "Заголовок H2" },
  { id: "h3", label: "H3", title: "Заголовок H3" },
  { id: "bulletList", label: "•", title: "Список" },
  { id: "orderedList", label: "1.", title: "Нумерованный список" },
  { id: "blockquote", label: "❝", title: "Цитата" },
  { id: "clearFormat", label: "Сброс", title: "Очистить форматирование" },
];

/** Применяет действие тулбара к редактору (кнопка -> команда). */
export function runTextToolbarAction(
  editor: Editor,
  actionId: TextToolbarActionId,
): boolean {
  const chain = editor.chain().focus();
  switch (actionId) {
    case "bold":
      return chain.toggleBold().run();
    case "italic":
      return chain.toggleItalic().run();
    case "strike":
      return chain.toggleStrike().run();
    case "h2":
      return chain.toggleHeading({ level: 2 }).run();
    case "h3":
      return chain.toggleHeading({ level: 3 }).run();
    case "bulletList":
      return chain.toggleBulletList().run();
    case "orderedList":
      return chain.toggleOrderedList().run();
    case "blockquote":
      return chain.toggleBlockquote().run();
    case "clearFormat":
      return chain.unsetAllMarks().clearNodes().run();
  }
}

/** Кнопка активна (подсвечена), если курсор/выделение в этом формате. */
export function isTextToolbarActionActive(
  editor: Editor,
  actionId: TextToolbarActionId,
): boolean {
  switch (actionId) {
    case "bold":
      return editor.isActive("bold");
    case "italic":
      return editor.isActive("italic");
    case "strike":
      return editor.isActive("strike");
    case "h2":
      return editor.isActive("heading", { level: 2 });
    case "h3":
      return editor.isActive("heading", { level: 3 });
    case "bulletList":
      return editor.isActive("bulletList");
    case "orderedList":
      return editor.isActive("orderedList");
    case "blockquote":
      return editor.isActive("blockquote");
    case "clearFormat":
      return false;
  }
}

/**
 * Ссылка на выделенном тексте (или вставка URL как текста со ссылкой,
 * если выделения нет). Не-https отклоняется.
 */
export function applyTextLink(editor: Editor, rawUrl: string): boolean {
  const url = rawUrl.trim();
  if (!isHttpsUrl(url)) {
    return false;
  }
  if (editor.state.selection.empty) {
    return editor
      .chain()
      .focus()
      .insertContent({
        type: "text",
        text: url,
        marks: [{ type: "link", attrs: { href: url } }],
      })
      .run();
  }
  return editor
    .chain()
    .focus()
    .extendMarkRange("link")
    .setLink({ href: url })
    .run();
}

/** Убирает ссылку с выделения/слова под курсором. */
export function removeTextLink(editor: Editor): boolean {
  return editor.chain().focus().extendMarkRange("link").unsetLink().run();
}

/**
 * Правило видимости булбла: непустое выделение в сфокусированном редакторе,
 * либо открытый режим правки ссылки (инлайн-инпут не даёт булблу спрятаться).
 * Используется в shouldShow BubbleMenu-компонента.
 */
export function isBubbleVisible(
  view: { hasFocus: () => boolean },
  state: { selection: { empty: boolean } },
  linkOpen: boolean,
): boolean {
  if (linkOpen) {
    return true;
  }
  return view.hasFocus() && !state.selection.empty;
}

/** Текущий href ссылки под курсором (для инлайн-инпута), иначе "". */
export function activeLinkHref(editor: Editor): string {
  const attributes: Record<string, unknown> = editor.getAttributes("link");
  const href = attributes["href"];
  return typeof href === "string" ? href : "";
}

/**
 * Контент редактора -> markdown для payload/draft.
 *
 * Сериализация идёт напрямую через стандартный MarkdownSerializerState
 * из prosemirror-markdown: у tiptap-markdown (getMarkdown) в override-слое
 * сериализатора баг с "выталкиванием" ограничителей жирного/курсива/зачёркнутого
 * из контейнерных блоков: `## **слово**` превращается в `## слово**`,
 * а соседний текст порой съедается. Парсинг markdown -> doc остаётся за
 * tiptap-markdown (расширение в RecipeTextEditor).
 */
const defaultNodes: Record<string, unknown> = defaultMarkdownSerializer.nodes;
const SERIALIZER_NODES = {
  ...defaultNodes,
  // Имена узлов TipTap: camelCase, у prosemirror-markdown: snake_case.
  bulletList: defaultNodes["bullet_list"],
  orderedList: defaultNodes["ordered_list"],
  listItem: defaultNodes["list_item"],
  codeBlock: defaultNodes["code_block"],
  horizontalRule: defaultNodes["horizontal_rule"],
  hardBreak: defaultNodes["hard_break"],
};
const defaultMarks = defaultMarkdownSerializer.marks;
const SERIALIZER_MARKS: Record<string, MarkSerializerSpec> = {
  bold: defaultMarks["strong"] as MarkSerializerSpec,
  italic: defaultMarks["em"] as MarkSerializerSpec,
  code: defaultMarks["code"] as MarkSerializerSpec,
  // Ссылки всегда в явной форме [текст](href): сохранённый markdown
  // гарантированно рендерится ссылкой и на странице, и в редакторе.
  link: {
    open: () => "[",
    close: (_state, mark) => `](${String(mark.attrs["href"])})`,
    mixable: false,
    expelEnclosingWhitespace: false,
  },
  // В дефолтном наборе зачёркнутого нет: TipTap использует mark "strike".
  strike: {
    open: "~~",
    close: "~~",
    mixable: true,
    expelEnclosingWhitespace: true,
  },
};

function serializeDocToMarkdown(
  doc: Parameters<SerializerState["renderContent"]>[0],
): string {
  const StateClass =
    MarkdownSerializerState as unknown as SerializerStateConstructor;
  const state = new StateClass(SERIALIZER_NODES, SERIALIZER_MARKS, {
    hardBreakNodeName: "hardBreak",
  });
  state.renderContent(doc);
  return state.out;
}

/**
 * Пустой редактор (isEmpty от TipTap, не по символам) даёт "": так
 * валидация "нет блоков-пустышек" остаётся честной.
 */
export function editorToMarkdown(editor: Editor): string {
  if (editor.isEmpty) {
    return "";
  }
  // ProseMirrorNode из @tiptap/core совместим с Node из prosemirror-model.
  const doc = editor.state.doc as unknown as Parameters<
    SerializerState["renderContent"]
  >[0];
  return serializeDocToMarkdown(doc);
}
