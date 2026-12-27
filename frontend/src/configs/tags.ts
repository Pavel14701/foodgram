/**
 * Дефолтные теги из ТЗ: слаги в порядке сида бэкенда
 * (backend/src/foodgram/seeding/constants.py::DEFAULT_TAGS):
 * breakfast Завтрак, lunch Обед, dinner Ужин, dessert Десерт, drink Напиток.
 *
 * Порядок важен: ряд фильтров на главной/избранном/пользователе строится
 * в этом порядке (см. components/recipes-list.tsx), теги на карточке
 * рецепта показываются дефолтными первыми (см. components/tags-container).
 * Проверка состава и порядка: src/configs/tags.test.ts.
 */
export const DEFAULT_TAG_SLUGS = [
  "breakfast",
  "lunch",
  "dinner",
  "dessert",
  "drink",
] as const;

export type DefaultTagSlug = (typeof DEFAULT_TAG_SLUGS)[number];

/** Позиция слага среди дефолтных; не-дефолтные: после всех (длина списка). */
export function defaultTagRank(slug: string | undefined): number {
  if (slug === undefined) {
    return DEFAULT_TAG_SLUGS.length;
  }
  const index = (DEFAULT_TAG_SLUGS as readonly string[]).indexOf(slug);
  return index === -1 ? DEFAULT_TAG_SLUGS.length : index;
}

/** Является ли слаг дефолтным тегом ТЗ. */
export function isDefaultTagSlug(slug: string): boolean {
  return (DEFAULT_TAG_SLUGS as readonly string[]).includes(slug);
}
