import { EditorContent, useEditor } from "@tiptap/react";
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
  isTextToolbarActionActive,
  removeTextLink,
  runTextToolbarAction,
} from "./toolbar";
import styles from "./recipe-text-editor.module.scss";

export interface RecipeTextEditorProps {
  /** Markdown на входе (prefill из blocks; простой текст → абзацы). */
  initialMarkdown: string;
  /**
   * Markdown после изменения; "" для пустого редактора (по editor.isEmpty,
   * не по символам) — валидация «нет пустышек» опирается на это.
   */
  onChange: (markdown: string) => void;
  /** aria-label области ввода (доступность + тесты). */
  ariaLabel?: string | undefined;
}

const TEXT_PLACEHOLDER = "Расскажите рецепт…";

/**
 * WYSIWYG-редактор текст-блока (методика VC.ru): юзер печатает обычный
 * текст, выделяет и жмёт кнопки тулбара; символы разметки не показываются
 * и не требуются. Сериализация в markdown через tiptap-markdown,
 * payload блока по-прежнему {kind:"text", text:"<markdown>"}.
 */
export function RecipeTextEditor({
  initialMarkdown,
  onChange,
  ariaLabel = "Текст блока",
}: RecipeTextEditorProps): ReactElement {
  const [linkOpen, setLinkOpen] = useState(false);
  const [linkValue, setLinkValue] = useState("");
  const [linkError, setLinkError] = useState("");
  const onChangeRef = useRef(onChange);

  useEffect(() => {
    onChangeRef.current = onChange;
  }, [onChange]);

  // useEditor до монтирования может вернуть false — нормализуем в null.
  const editorInstance = useEditor({
    // H1 запрещён: у страницы рецепта есть собственный title.
    extensions: [
      StarterKit.configure({ heading: { levels: [2, 3] } }),
      Link.configure({ openOnClick: false, autolink: true }),
      Placeholder.configure({ placeholder: TEXT_PLACEHOLDER }),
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

  return (
    <div className={styles.editor}>
      <div
        className={styles.toolbar}
        role="toolbar"
        aria-label="Форматирование текста"
      >
        {TEXT_TOOLBAR_ACTIONS.map((action) => (
          <button
            key={action.id}
            type="button"
            title={action.title}
            aria-label={action.title}
            aria-pressed={
              editor !== null && isTextToolbarActionActive(editor, action.id)
            }
            className={cn(styles.tool, {
              [styles.toolActive]:
                editor !== null &&
                isTextToolbarActionActive(editor, action.id),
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
          className={cn(styles.tool, styles.toolText, {
            [styles.toolActive]: linkOpen || editor?.isActive("link") === true,
          })}
          onClick={() => {
            handleToggleLink();
          }}
        >
          Ссылка
        </button>
      </div>
      {linkOpen && (
        <div className={styles.linkRow}>
          <input
            className={styles.linkInput}
            placeholder="https://ссылка на источник"
            value={linkValue}
            onChange={handleLinkInputChange}
            onKeyDown={handleLinkInputKeyDown}
          />
          <button
            type="button"
            className={styles.linkApply}
            onClick={() => {
              handleApplyLink();
            }}
          >
            Применить
          </button>
          {editor !== null && editor.isActive("link") && (
            <button
              type="button"
              className={styles.linkRemove}
              onClick={() => {
                handleRemoveLink();
              }}
            >
              Убрать ссылку
            </button>
          )}
          <button
            type="button"
            className={styles.linkCancel}
            onClick={() => {
              setLinkOpen(false);
              setLinkError("");
            }}
          >
            Отмена
          </button>
        </div>
      )}
      {linkError && <p className={styles.linkError}>{linkError}</p>}
      <div className={styles.editorBox}>
        <EditorContent editor={editorInstance} />
      </div>
    </div>
  );
}

export default RecipeTextEditor;
