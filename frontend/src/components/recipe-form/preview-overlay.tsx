import type { ReactElement } from "react";
import { Container } from "../container";
import { Button } from "../button";
import { SingleCardView } from "../../pages/single-card/single-card-view";
import type {
  SingleCardViewAuthor,
  SingleCardViewTag,
} from "../../pages/single-card/single-card-view";
import type { RecipeBlockView } from "../../utils/recipe-blocks";
import styles from "../../pages/recipe.module.scss";

interface PreviewOverlayProps {
  /** Обложка: object URL файла или ссылка на залитую (edit). */
  coverPreviewUrl: string | null;
  recipeName: string;
  author: SingleCardViewAuthor;
  tags: readonly SingleCardViewTag[];
  cookingTime: number;
  ingredientLines: readonly string[];
  blocks: readonly RecipeBlockView[];
  /** "Опубликовать" из предпросмотра. */
  onPublish: () => void;
  /** "Вернуться к редактированию". */
  onClose: () => void;
}

/**
 * Полноэкранный предпросмотр: липкая панель сверху и рецепт той же
 * вёрсткой, что страница (SingleCardView в режиме preview).
 */
export function PreviewOverlay({
  coverPreviewUrl,
  recipeName,
  author,
  tags,
  cookingTime,
  ingredientLines,
  blocks,
  onPublish,
  onClose,
}: PreviewOverlayProps): ReactElement {
  return (
    <div
      className={styles.previewOverlay}
      role="dialog"
      aria-label="Предпросмотр рецепта"
    >
      <div className={styles.previewTop}>
        <h2 className={styles.previewHeading}>Предпросмотр</h2>
        <div className={styles.previewActions}>
          <Button modifier="style_dark" type="button" clickHandler={onPublish}>
            Опубликовать
          </Button>
          <div
            className={styles.previewReturn}
            onClick={() => {
              onClose();
            }}
          >
            Вернуться к редактированию
          </div>
        </div>
      </div>
      {/* Рецепт той же вёрсткой, что страница: SingleCardView в режиме
          preview: тот же Container, те же классы single-card, но без
          кнопок-мутаций и с автором без ссылки. */}
      <Container>
        <SingleCardView
          mode="preview"
          image={coverPreviewUrl}
          name={recipeName}
          author={author}
          tags={tags}
          cookingTime={cookingTime}
          ingredientLines={ingredientLines}
          blocks={blocks}
        />
      </Container>
    </div>
  );
}
