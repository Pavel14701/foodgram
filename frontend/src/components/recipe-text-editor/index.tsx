import { BubbleMenu, EditorContent, useEditor } from "@tiptap/react";
import type { Editor } from "@tiptap/core";
import StarterKit from "@tiptap/starter-kit";
import Link from "@tiptap/extension-link";
import Placeholder from "@tiptap/extension-placeholder";
import { Markdown } from "tiptap-markdown";
import { useEffect, useRef, useState } from "react";
import type { ChangeEvent, KeyboardEvent, ReactElement } from "react";
import cn from "classnames";
import {
  TEXT_TOOLBAR_ACTIONS,
  activeLinkHref,
  applyTextLink,
  editorToMarkdown,
  isBubbleVisible,
  isTextToolbarActionActive,
  removeTextLink,
  runTextToolbarAction,
} from "./toolbar";
import styles from "./recipe-text-editor.module.scss";

export interface RecipeTextEditorProps {
  /** Markdown на входе (prefill из blocks; простой текст -> абзацы). */
  initialMarkdown: string;
  /**
   * Markdown после изменения; "" для пустого редактора (по editor.isEmpty,
   * не по символам): валидация "нет пустышек" опирается на это.
   */
  onChange: (markdown: string) => void;
  /** aria-label области ввода (доступность + тесты). */
  ariaLabel?: string | undefined;
  /** Плейсхолдер пустого редактора (первый блок: "Расскажите рецепт..."). */
  placeholder?: string | undefined;
  /** Готовый инстанс редактора (интеграции/тесты булбла). */
  onReady?: (editor: Editor) => void;
}

const DEFAULT_PLACEHOLDER = "Расскажите рецепт...";

/**
 * WYSIWYG-редактор текст-блока (методика VC.ru / Palta): чистая пишущая
 * поверхность без хрома; форматирование: плавающим тулбаром при
 * выделении текста (BubbleMenu), символы разметки не показываются и не
 * требуются. Сериализация в markdown: editorToMarkdown (эталонный
 * сериализатор prosemirror-markdown), парсинг: tiptap-markdown;
 * payload блока по-прежнему {kind:"text", text:"<markdown>"}.
 */
export function RecipeTextEditor({
  initialMarkdown,
  onChange,
  ariaLabel = "Текст блока",
  placeholder = DEFAULT_PLACEHOLDER,
  onReady,
}: RecipeTextEditorProps): ReactElement {
  const [linkOpen, setLinkOpen] = useState(false);
  const [linkValue, setLinkValue] = useState("");
  const [linkError, setLinkError] = useState("");
  const onChangeRef = useRef(onChange);
  const onReadyRef = useRef(onReady);
  const linkOpenRef = useRef(false);

  useEffect(() => {
    onChangeRef.current = onChange;
  }, [onChange]);

  useEffect(() => {
    onReadyRef.current = onReady;
  }, [onReady]);

  // Режим правки ссылки: булбл не прячется, пока открыт инлайн-инпут.
  useEffect(() => {
    linkOpenRef.current = linkOpen;
  }, [linkOpen]);

  // useEditor до монтирования может вернуть false: нормализуем в null.
  const editorInstance = useEditor({
    // H1 запрещён: у страницы рецепта есть собственный title.
    extensions: [
      StarterKit.configure({ heading: { levels: [2, 3] } }),
      Link.configure({ openOnClick: false, autolink: true }),
      Placeholder.configure({ placeholder }),
      Markdown.configure({ html: false, breaks: false }),
    ],
    content: initialMarkdown,
    editorProps: {
      attributes: {
        role: "textbox",
        "aria-multiline": "true",
        "aria-label": ariaLabel,
        class: styles.editorArea,
      },
    },
    onUpdate: ({ editor }) => {
      onChangeRef.current(editorToMarkdown(editor));
    },
  });
  const editor = editorInstance ?? null;

  useEffect(() => {
    if (editorInstance) {
      onReadyRef.current?.(editorInstance);
    }
  }, [editorInstance]);

  const handleToolbarAction = (
    actionId: Parameters<typeof runTextToolbarAction>[1],
  ): void => {
    if (editor !== null) {
      runTextToolbarAction(editor, actionId);
    }
  };

  const handleToggleLink = (): void => {
    if (editor === null) {
      return;
    }
    if (linkOpen) {
      setLinkOpen(false);
      setLinkError("");
      return;
    }
    setLinkValue(editor.isActive("link") ? activeLinkHref(editor) : "");
    setLinkError("");
    setLinkOpen(true);
  };

  const handleApplyLink = (): void => {
    if (editor === null) {
      return;
    }
    if (!applyTextLink(editor, linkValue)) {
      setLinkError("Ссылка должна начинаться с https://");
      return;
    }
    setLinkError("");
    setLinkOpen(false);
    setLinkValue("");
  };

  const handleRemoveLink = (): void => {
    if (editor !== null) {
      removeTextLink(editor);
    }
    setLinkError("");
    setLinkOpen(false);
    setLinkValue("");
  };

  const handleLinkInputChange = (
    event: ChangeEvent<HTMLInputElement>,
  ): void => {
    setLinkError("");
    setLinkValue(event.target.value);
  };

  const handleLinkInputKeyDown = (
    event: KeyboardEvent<HTMLInputElement>,
  ): void => {
    if (event.key === "Enter") {
      event.preventDefault();
      handleApplyLink();
    }
  };

  /** Булбл виден при выделении; режим правки ссылки держит его открытым. */
  const shouldShowBubble = ({
    view,
    state,
  }: {
    view: { hasFocus: () => boolean };
    state: { selection: { empty: boolean } };
  }): boolean => isBubbleVisible(view, state, linkOpenRef.current);

  const bubbleTools = (
    <>
      {TEXT_TOOLBAR_ACTIONS.map((action) => (
        <button
          key={action.id}
          type="button"
          title={action.title}
          aria-label={action.title}
          aria-pressed={
            editor !== null && isTextToolbarActionActive(editor, action.id)
          }
          className={cn(styles.bubbleTool, {
            [styles.bubbleToolActive]:
              editor !== null && isTextToolbarActionActive(editor, action.id),
            [styles.toolBold]: action.id === "bold",
            [styles.toolItalic]: action.id === "italic",
            [styles.toolStrike]: action.id === "strike",
          })}
          onClick={() => {
            handleToolbarAction(action.id);
          }}
        >
          {action.label}
        </button>
      ))}
      <button
        type="button"
        title="Ссылка"
        aria-label="Ссылка"
        className={cn(styles.bubbleTool, styles.bubbleToolText, {
          [styles.bubbleToolActive]: linkOpen,
        })}
        onClick={() => {
          handleToggleLink();
        }}
      >
        Ссылка
      </button>
    </>
  );

  const bubbleLinkRow = linkOpen && (
    <div className={styles.bubbleLinkRow}>
      <input
        className={styles.bubbleLinkInput}
        placeholder="https://ссылка на источник"
        value={linkValue}
        autoFocus
        onChange={handleLinkInputChange}
        onKeyDown={handleLinkInputKeyDown}
      />
      <button
        type="button"
        className={styles.bubbleLinkApply}
        onClick={() => {
          handleApplyLink();
        }}
      >
        Применить
      </button>
      {editor !== null && editor.isActive("link") && (
        <button
          type="button"
          className={styles.bubbleLinkRemove}
          onClick={() => {
            handleRemoveLink();
          }}
        >
          Убрать
        </button>
      )}
      <button
        type="button"
        className={styles.bubbleLinkCancel}
        onClick={() => {
          setLinkOpen(false);
          setLinkError("");
        }}
      >
        Отмена
      </button>
    </div>
  );

  return (
    <div className={styles.editor}>
      {editor !== null && (
        <BubbleMenu
          editor={editorInstance}
          shouldShow={shouldShowBubble}
          tippyOptions={{ maxWidth: "none" }}
        >
          <div
            className={styles.bubble}
            role="toolbar"
            aria-label="Форматирование текста"
          >
            {bubbleTools}
            {bubbleLinkRow}
          </div>
        </BubbleMenu>
      )}
      {linkError && <p className={styles.bubbleLinkError}>{linkError}</p>}
      <div className={styles.editorBox}>
        <EditorContent editor={editorInstance} />
      </div>
    </div>
  );
}

export default RecipeTextEditor;
