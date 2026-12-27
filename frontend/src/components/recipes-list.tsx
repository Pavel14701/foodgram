import {
  keepPreviousData,
  useMutation,
  useQuery,
} from "@tanstack/react-query";
import cn from "classnames";
import { useEffect, useId, useRef, useState } from "react";
import type { KeyboardEvent, ReactElement, ReactNode } from "react";
import { useSearchParams } from "react-router";
import { api } from "../api";
import type { components } from "../api/generated/types";
import { DEFAULT_TAG_SLUGS, isDefaultTagSlug } from "../configs/tags";
import { getErrorMessage } from "../configs/errors";
import {
  applyRecipeUpdate,
  invalidateFlagDependentQueries,
  patchRecipeFlags,
  queryKeys,
  STALE,
} from "../di/query-cache";
import type { RecipesQueryParams } from "../di/query-cache";
import { queryClient } from "../di/QueryProvider";
import { Card } from "./card";
import { CardList } from "./card-list";
import { Checkbox } from "./checkbox";
import { Container } from "./container";
import { ErrorText } from "./error-text";
import { Icons } from "./icons";
import { Input } from "./input";
import { Main } from "./main";
import { Pagination } from "./pagination";
import { Title } from "./title";
import { readPageParam, writePageParam } from "../utils/page-param";
import formStyles from "./form.module.scss";
import styles from "../pages/pages.module.scss";

type TagOut = components["schemas"]["TagOut"];
type RecipeOut = components["schemas"]["RecipeOut"];

/** Пилюля тега в ряду фильтров (id: строка для слагов вне каталога). */
interface TagRowItem {
  id: number | string;
  name: string;
  slug: string;
}

const TAG_SEARCH_DEBOUNCE_MS = 200;
const TAG_SEARCH_LIMIT = 8;

export interface RecipesListProps {
  title?: string | undefined;
  updateOrders: (add: boolean) => void;
  is_favorited?: 0 | 1 | undefined;
  author?: number | undefined;
  header?: ReactNode;
  isReady?: boolean | undefined;
}

export function RecipesList({
  title = "Рецепты",
  updateOrders,
  is_favorited,
  author,
  header,
  isReady = true,
}: RecipesListProps): ReactElement {
  // Состояние списка живёт в URL: переживает refresh и "назад".
  // page: целое >=1, иначе 1. tags: запятые-слаги включённых тегов;
  // параметр отсутствует при дефолте "все включены".
  const [searchParams, setSearchParams] = useSearchParams();
  const [mutationError, setMutationError] = useState("");

  const tagsQuery = useQuery({
    queryKey: queryKeys.tags(),
    queryFn: api.tags.listTags,
    staleTime: STALE.tags,
  });

  const allTags: TagOut[] = tagsQuery.data ?? [];
  const tagsParam = searchParams.get("tags");
  const enabledSlugs =
    tagsParam === null
      ? null
      : tagsParam.split(",").filter((slug) => slug !== "");
  const recipesPage = readPageParam(searchParams);

  // Ряд фильтров: 5 дефолтных пилюль в порядке сида ТЗ (отсутствующие в
  // каталоге пропускаются) + не-дефолтные слаги из ?tags= (глубокая ссылка
  // или добавленные через поиск): весь каталог сюда не попадает.
  const tagsBySlug = new Map(allTags.map((tag) => [tag.slug, tag]));
  const defaultTags: TagOut[] = DEFAULT_TAG_SLUGS.flatMap((slug) => {
    const tag = tagsBySlug.get(slug);
    return tag === undefined ? [] : [tag];
  });
  const extraTags: TagRowItem[] = (enabledSlugs ?? [])
    .filter((slug) => !isDefaultTagSlug(slug))
    .map((slug) => {
      const tag = tagsBySlug.get(slug);
      return tag === undefined
        ? { id: slug, name: slug, slug }
        : { id: tag.id, name: tag.name, slug: tag.slug };
    });

  const isSlugEnabled = (slug: string): boolean =>
    enabledSlugs === null || enabledSlugs.includes(slug);

  const recipesParams: RecipesQueryParams = { page: recipesPage };
  if (enabledSlugs !== null) {
    recipesParams.tags = enabledSlugs;
  }
  if (is_favorited !== undefined) {
    recipesParams.is_favorited = is_favorited;
  }
  if (author !== undefined) {
    recipesParams.author = author;
  }

  const recipesQuery = useQuery({
    queryKey: queryKeys.recipes(recipesParams),
    queryFn: () => api.recipes.listRecipes(recipesParams),
    placeholderData: keepPreviousData,
    enabled: isReady,
    staleTime: STALE.recipes,
  });

  const likeMutation = useMutation({
    mutationFn: ({
      id,
      toLike,
    }: {
      id: number;
      toLike: boolean;
    }): Promise<RecipeOut | undefined> =>
      toLike
        ? api.recipes.addFavorite(id)
        : api.recipes.removeFavorite(id).then(() => undefined),
    onSuccess: (updated, { id, toLike }) => {
      if (updated === undefined) {
        patchRecipeFlags(queryClient, id, { is_favorited: toLike });
      } else {
        applyRecipeUpdate(queryClient, updated);
      }
      invalidateFlagDependentQueries(queryClient, { is_favorited: toLike });
      setMutationError("");
    },
    onError: (error: unknown) => {
      setMutationError(getErrorMessage(error));
    },
  });

  const addToCartMutation = useMutation({
    mutationFn: ({
      id,
      toAdd,
    }: {
      id: number;
      toAdd: boolean;
      callback?: ((add: boolean) => void) | undefined;
    }): Promise<RecipeOut | undefined> =>
      toAdd
        ? api.recipes.addToShoppingCart(id)
        : api.recipes.removeFromShoppingCart(id).then(() => undefined),
    onSuccess: (updated, { id, toAdd, callback }) => {
      if (updated === undefined) {
        patchRecipeFlags(queryClient, id, {
          is_in_shopping_cart: toAdd,
        });
      } else {
        applyRecipeUpdate(queryClient, updated);
      }
      invalidateFlagDependentQueries(queryClient, {
        is_in_shopping_cart: toAdd,
      });
      updateOrders(toAdd);
      callback?.(toAdd);
      setMutationError("");
    },
    onError: (error: unknown) => {
      setMutationError(getErrorMessage(error));
    },
  });

  /**
   * Пишет включённые слаги в URL и сбрасывает страницу в 1 (replace -
   * фильтры не плодят записи истории). Состояние "все дефолтные включены,
   * посторонних в фильтре нет": дефолт, параметр не пишем.
   */
  const writeTagsParam = (nextSlugs: string[]): void => {
    const coversCatalog = allTags.every((tag) => nextSlugs.includes(tag.slug));
    const defaultsOnly = nextSlugs.every((slug) => isDefaultTagSlug(slug));
    const next = new URLSearchParams(searchParams);
    if (coversCatalog && defaultsOnly) {
      next.delete("tags");
    } else {
      next.set("tags", nextSlugs.join(","));
    }
    writePageParam(next, 1);
    setSearchParams(next, { replace: true });
  };

  /** Клик по пилюле: переключение включённости тега. */
  const toggleTag = (slug: number | string): void => {
    const target = String(slug);
    const current = enabledSlugs ?? defaultTags.map((tag) => tag.slug);
    const nextSlugs = current.includes(target)
      ? current.filter((entry) => entry !== target)
      : [...current, target];
    writeTagsParam(nextSlugs);
  };

  /** Крестик на добавленной пилюле: убрать тег из ряда и из ?tags=. */
  const removeTag = (slug: string): void => {
    const current = enabledSlugs ?? [];
    writeTagsParam(current.filter((entry) => entry !== slug));
  };

  // Поиск тега: >=1 символ -> debounce 200 мс -> фильтрация каталога
  // (кэш TanStack, ключ queryKeys.tags()) по подстроке без учёта
  // регистра; максимум 8 результатов, без тегов уже в ряду.
  const [tagSearch, setTagSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [searchOpen, setSearchOpen] = useState(false);
  const [activeOptionIndex, setActiveOptionIndex] = useState(-1);
  const searchWrapRef = useRef<HTMLDivElement | null>(null);
  const listboxId = useId();

  const trimmedSearch = tagSearch.trim();
  useEffect(() => {
    if (trimmedSearch === "") {
      // пустой ввод: дропдаун закрыт вычислением (dropdownOpen ниже);
      // setState в теле эффекта запрещён правилом react-hooks
      return undefined;
    }
    const timer = window.setTimeout(() => {
      setDebouncedSearch(trimmedSearch);
      setSearchOpen(true);
      setActiveOptionIndex(-1);
    }, TAG_SEARCH_DEBOUNCE_MS);
    return () => {
      window.clearTimeout(timer);
    };
  }, [trimmedSearch]);

  const rowSlugs = new Set<string>([
    ...defaultTags.map((tag) => tag.slug),
    ...extraTags.map((tag) => tag.slug),
  ]);
  const searchQuery = debouncedSearch.toLowerCase();
  const searchResults: TagOut[] =
    searchQuery === ""
      ? []
      : allTags
          .filter(
            (tag) =>
              !rowSlugs.has(tag.slug) &&
              tag.name.toLowerCase().includes(searchQuery),
          )
          .slice(0, TAG_SEARCH_LIMIT);
  const dropdownOpen = searchOpen && trimmedSearch !== "";

  const addTagFromSearch = (slug: string): void => {
    const current = enabledSlugs ?? defaultTags.map((tag) => tag.slug);
    writeTagsParam(current.includes(slug) ? current : [...current, slug]);
  };

  const pickSearchResult = (slug: string): void => {
    addTagFromSearch(slug);
    setTagSearch("");
    setSearchOpen(false);
    setActiveOptionIndex(-1);
  };

  const moveSearchHighlight = (delta: number): void => {
    setActiveOptionIndex((previous) => {
      const count = searchResults.length;
      if (count === 0) {
        return -1;
      }
      const next = previous + delta;
      if (next < 0) {
        return count - 1;
      }
      if (next >= count) {
        return 0;
      }
      return next;
    });
  };

  const handleSearchKeyDown = (
    event: KeyboardEvent<HTMLInputElement>,
  ): void => {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      moveSearchHighlight(1);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      moveSearchHighlight(-1);
    } else if (event.key === "Enter") {
      event.preventDefault();
      // Enter без навигации стрелками добавляет первый результат
      const index =
        activeOptionIndex >= 0 && activeOptionIndex < searchResults.length
          ? activeOptionIndex
          : 0;
      const picked = searchResults[index];
      if (picked !== undefined) {
        pickSearchResult(picked.slug);
      }
    } else if (event.key === "Escape") {
      setSearchOpen(false);
      setActiveOptionIndex(-1);
    }
  };

  // Клик мимо поиска закрывает дропдаун
  useEffect(() => {
    if (!dropdownOpen) {
      return undefined;
    }
    const handleMouseDown = (event: MouseEvent): void => {
      if (
        searchWrapRef.current !== null &&
        event.target instanceof Node &&
        !searchWrapRef.current.contains(event.target)
      ) {
        setSearchOpen(false);
        setActiveOptionIndex(-1);
      }
    };
    document.addEventListener("mousedown", handleMouseDown);
    return () => {
      document.removeEventListener("mousedown", handleMouseDown);
    };
  }, [dropdownOpen]);

  const handlePageChange = (nextPage: number): void => {
    if (nextPage === recipesPage) {
      return;
    }
    // Обычная запись (push): "назад" вернёт к прежней странице списка.
    const next = new URLSearchParams(searchParams);
    writePageParam(next, nextPage);
    setSearchParams(next);
    // Скролл: только на явный клик пользователя, не на монтирование.
    window.scrollTo(0, 0);
  };

  const recipes = recipesQuery.data?.page.object_list ?? [];
  const recipesCount = recipesQuery.data?.count ?? 0;

  return (
    <Main>
      <Container
        className={header !== undefined ? styles.container : undefined}
      >
        <title>{title}</title>
        <meta name="description" content={`Фудграм - ${title}`} />
        <meta property="og:title" content={title} />
        <div className={styles.title}>
          {header ?? <Title title={title} />}
          <div className={styles.tagRow}>
            {defaultTags.map((tag) => (
              <Checkbox
                key={tag.slug}
                id={tag.slug}
                name={tag.name}
                value={isSlugEnabled(tag.slug)}
                onChange={toggleTag}
              />
            ))}
            {extraTags.map((tag) => (
              <div
                key={tag.slug}
                className={cn(
                  formStyles["checkbox-container"],
                  formStyles.checkbox_active,
                )}
                onClick={() => {
                  toggleTag(tag.slug);
                }}
              >
                {tag.name}
                <button
                  type="button"
                  className={styles.tagRowRemove}
                  aria-label={`Убрать тег ${tag.name}`}
                  onClick={(event) => {
                    event.stopPropagation();
                    removeTag(tag.slug);
                  }}
                >
                  <Icons.PopupClose />
                </button>
              </div>
            ))}
            <div className={styles.tagSearchWrap} ref={searchWrapRef}>
              <span className={styles.tagSearchIcon} aria-hidden="true">
                <Icons.SearchIcon />
              </span>
              <Input
                aria-label="Поиск тега"
                aria-autocomplete="list"
                aria-controls={dropdownOpen ? listboxId : undefined}
                aria-expanded={dropdownOpen}
                aria-activedescendant={
                  dropdownOpen && activeOptionIndex >= 0
                    ? `${listboxId}-option-${String(activeOptionIndex)}`
                    : undefined
                }
                role="combobox"
                className={styles.tagSearchBox}
                inputClassName={styles.tagSearchField}
                placeholder="Найти тег"
                value={tagSearch}
                onChange={(event) => {
                  setTagSearch(event.target.value);
                  setActiveOptionIndex(-1);
                }}
                onKeyDown={handleSearchKeyDown}
              />
              {dropdownOpen && (
                <div
                  className={styles.tagSearchOptions}
                  id={listboxId}
                  role="listbox"
                >
                  {searchResults.length === 0 ? (
                    <div className={styles.tagSearchEmpty}>
                      Ничего не найдено
                    </div>
                  ) : (
                    searchResults.map((tag, index) => (
                      <div
                        key={tag.slug}
                        id={`${listboxId}-option-${String(index)}`}
                        className={cn(styles.tagSearchOption, {
                          [styles.tagSearchOptionActive]:
                            index === activeOptionIndex,
                        })}
                        role="option"
                        aria-selected={index === activeOptionIndex}
                        onClick={() => {
                          pickSearchResult(tag.slug);
                        }}
                      >
                        {tag.name}
                      </div>
                    ))
                  )}
                </div>
              )}
            </div>
          </div>
        </div>
        {recipesQuery.error !== null && (
          <ErrorText>{getErrorMessage(recipesQuery.error)}</ErrorText>
        )}
        {mutationError !== "" && <ErrorText>{mutationError}</ErrorText>}
        {recipes.length > 0 && (
          <CardList>
            {recipes.map((card) => (
              <Card
                key={card.id}
                {...card}
                updateOrders={updateOrders}
                handleLike={(payload) => {
                  likeMutation.mutate(payload);
                }}
                handleAddToCart={(payload) => {
                  addToCartMutation.mutate(payload);
                }}
              />
            ))}
          </CardList>
        )}
        {recipes.length === 0 && recipesQuery.isSuccess && (
          <p className={styles.empty}>Здесь пока нет рецептов</p>
        )}
        <Pagination
          count={recipesCount}
          limit={6}
          page={recipesPage}
          onPageChange={handlePageChange}
        />
      </Container>
    </Main>
  );
}

export default RecipesList;
