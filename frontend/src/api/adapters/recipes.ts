import { request, requestBlob } from "../client";
import type { components } from "../generated/types";
import { uploadImage } from "./uploads";

type Schemas = components["schemas"];

/**
 * Вариант разметки фото-блока. normal: обычная ширина по центру секции,
 * wide: вся ширина секции, float_left/float_right: обтекание текстом.
 */
export type RecipeImageLayout =
  "normal" | "wide" | "float_left" | "float_right";

/**
 * Вариант показа блока-галереи. normal: центрированный ряд по натуральным
 * пропорциям с переносом (дефолт), strip: горизонтальная лента с прокруткой,
 * carousel: карусель по одному фото, collage: коллаж-сетка.
 */
export type RecipeGalleryLayout = "normal" | "strip" | "carousel" | "collage";

/** Вариант разметки любого медиа-блока (image или gallery). */
export type RecipeLayout = RecipeImageLayout | RecipeGalleryLayout;

/**
 * Блок контента в payload создания/обновления рецепта (блоковый редактор):
 * kind=text -> text (markdown, непустой); kind=image|video -> upload_key из
 * presign (purpose=recipe_attachment); kind=video_link -> https-url;
 * kind=gallery -> непустой items (upload_key). Порядок массива = порядок
 * блоков, минимум 1 блок. Полей text/attachments в payload больше нет.
 * `layout`: только для kind=image|gallery (опционален, дефолт normal;
 * у image: RecipeImageLayout, у gallery: RecipeGalleryLayout).
 */
export type RecipeBlockInput = Omit<Schemas["RecipeBlockInput"], "layout"> & {
  layout?: RecipeLayout;
};

/** Картинка внутри блока-галереи детального ответа; `url` готов для показа. */
export type RecipeGalleryItemOut = Schemas["RecipeGalleryItemOut"];

/**
 * Блок контента в детальном ответе рецепта (порядок = поле `order`).
 * kind=text -> `text`; kind=image|video|video_link -> `url`; kind=gallery ->
 * `items` с готовыми url. В списках рецептов блоков нет (text-превью как
 * раньше). `layout`: только для kind=image|gallery (опционален, дефолт
 * normal; у image: RecipeImageLayout, у gallery: RecipeGalleryLayout).
 */
export type RecipeBlockOut = Omit<Schemas["RecipeBlockOut"], "layout"> & {
  layout?: RecipeLayout;
};

/** Альтернатива в ответе (вариация ингредиента "или то, или то"). */
export type IngredientAlternativeOut =
  Schemas["RecipeIngredientAlternativeOut"];

/** Ингредиент в payload: одинаковая `group` (uuid) у 2+ позиций = вариация. */
export type RecipeIngredientPayload = Schemas["RecipeIngredientInput"];

/** Ингредиент детального ответа (с `alternatives` для вариаций). */
export type RecipeIngredientDetailOut = Schemas["RecipeIngredientOut"];

/**
 * RecipeOut детального ответа: blocks (упорядоченные блоки контента) +
 * text (денормализованное превью из text-блоков); в списках: RecipeListOut
 * с text-превью и без blocks.
 */
export type RecipeDetailOut = Schemas["RecipeOut"];

/**
 * object_key из публичного URL хранилища. Контракт хранилища:
 * public_url = {storage_public_host}/{object_key}, поэтому pathname
 * (без ведущего слэша) совпадает с object_key: {prefix}/{user_id}/{uuid}.{ext}.
 * Нужен, чтобы при PATCH отправить неизменённые файловые вложения
 * повторно через upload_key. URL не распарсился -> null.
 */
export function uploadKeyFromUrl(url: string): string | null {
  try {
    const parsed = new URL(url);
    const key = decodeURIComponent(parsed.pathname).replace(/^\/+/, "");
    return key === "" ? null : key;
  } catch {
    return null;
  }
}

export interface ListRecipesParams {
  page?: number;
  limit?: number;
  is_favorited?: 0 | 1;
  is_in_shopping_cart?: 0 | 1;
  author?: number;
  tags?: string[];
}

export async function listRecipes(
  params: ListRecipesParams = {},
): Promise<Schemas["PaginatedRecipeOut"]> {
  const query = new URLSearchParams();
  if (params.page !== undefined) query.set("page", String(params.page));
  if (params.limit !== undefined) query.set("limit", String(params.limit));
  if (params.is_favorited !== undefined)
    query.set("is_favorited", String(params.is_favorited));
  if (params.is_in_shopping_cart !== undefined)
    query.set("is_in_shopping_cart", String(params.is_in_shopping_cart));
  if (params.author !== undefined) query.set("author", String(params.author));
  if (params.tags !== undefined) {
    for (const tag of params.tags) query.append("tags", tag);
  }
  const queryString = query.toString();
  const path = queryString
    ? `/api/v1/recipes/?${queryString}`
    : "/api/v1/recipes/";
  return request<Schemas["PaginatedRecipeOut"]>(path);
}

/**
 * Максимум записей на одну страницу: контракт API ограничивает
 * query-параметр `limit` значением <= 100.
 */
const MAX_PAGE_LIMIT = 100;

/**
 * Загружает полный список рецептов по фильтрам `params` пагинированной
 * догрузкой: запрашивает страницы по `MAX_PAGE_LIMIT` записей, пока не
 * соберёт все `count`. Возвращает ответ в формате PaginatedRecipeOut,
 * где `page.object_list`: плоский массив всех собранных рецептов.
 */
export async function listRecipesAll(
  params: ListRecipesParams = {},
): Promise<Schemas["PaginatedRecipeOut"]> {
  const collected: Schemas["RecipeListOut"][] = [];

  // Первая страница: по ней узнаём общий count.
  const first = await listRecipes({
    ...params,
    page: 1,
    limit: MAX_PAGE_LIMIT,
  });
  const { count } = first;
  collected.push(...first.page.object_list);

  // Догружаем остальные страницы, пока собрано меньше count
  // (после загрузки N страниц получено (N - 1) * MAX_PAGE_LIMIT записей).
  for (let page = 2; (page - 1) * MAX_PAGE_LIMIT < count; page += 1) {
    const next = await listRecipes({ ...params, page, limit: MAX_PAGE_LIMIT });
    if (next.page.object_list.length === 0) break;
    collected.push(...next.page.object_list);
  }

  return {
    count,
    num_pages: Math.max(1, Math.ceil(count / MAX_PAGE_LIMIT)),
    per_page: MAX_PAGE_LIMIT,
    page: { number: 1, object_list: collected },
  };
}

export async function getRecipe(recipeId: number): Promise<RecipeDetailOut> {
  return request<RecipeDetailOut>(`/api/v1/recipes/${String(recipeId)}/`);
}

export type CreateRecipeInput = Omit<
  Schemas["RecipeCreateIn"],
  "image_key"
> & {
  image_key?: string;
  file?: File;
};

/** Тело POST /api/v1/recipes/ после разрешения обложки. */
type RecipeCreateBody = Omit<CreateRecipeInput, "file" | "image_key"> & {
  image_key: string;
};

export async function createRecipe(
  input: CreateRecipeInput,
): Promise<RecipeDetailOut> {
  const { file, image_key } = input;
  let resolvedKey = image_key;
  if (file !== undefined && resolvedKey === undefined) {
    const presign = await uploadImage(file, "recipe_image");
    resolvedKey = presign.object_key;
  }
  if (resolvedKey === undefined) {
    throw new Error("createRecipe: нужен либо `file`, либо `image_key`");
  }
  if (input.blocks.length === 0) {
    throw new Error("createRecipe: нужен хотя бы один блок контента");
  }
  const body: RecipeCreateBody = {
    name: input.name,
    image_key: resolvedKey,
    tags: input.tags,
    cooking_time: input.cooking_time,
    ingredients: input.ingredients,
    blocks: input.blocks,
  };
  return request<RecipeDetailOut>("/api/v1/recipes/", {
    method: "POST",
    body,
  });
}

export type UpdateRecipeInput = Omit<
  Schemas["RecipeUpdateIn"],
  "image_key"
> & {
  image_key?: string;
  file?: File;
};

export async function updateRecipe(
  recipeId: number,
  input: UpdateRecipeInput,
): Promise<RecipeDetailOut> {
  const { file, image_key } = input;
  let resolvedKey = image_key;
  if (file !== undefined) {
    const presign = await uploadImage(file, "recipe_image");
    resolvedKey = presign.object_key;
  }
  const body: Omit<UpdateRecipeInput, "file"> = {};
  if (input.name !== undefined) body.name = input.name;
  if (input.tags !== undefined) body.tags = input.tags;
  if (input.cooking_time !== undefined) body.cooking_time = input.cooking_time;
  if (input.ingredients !== undefined) body.ingredients = input.ingredients;
  if (input.blocks !== undefined) body.blocks = input.blocks;
  if (resolvedKey !== undefined) body.image_key = resolvedKey;
  return request<RecipeDetailOut>(`/api/v1/recipes/${String(recipeId)}/`, {
    method: "PATCH",
    body,
  });
}

export async function deleteRecipe(recipeId: number): Promise<void> {
  return request<undefined>(`/api/v1/recipes/${String(recipeId)}/`, {
    method: "DELETE",
  });
}

export async function addFavorite(recipeId: number): Promise<RecipeDetailOut> {
  return request<RecipeDetailOut>(
    `/api/v1/recipes/${String(recipeId)}/favorite/`,
    { method: "POST" },
  );
}

export async function removeFavorite(recipeId: number): Promise<void> {
  return request<undefined>(`/api/v1/recipes/${String(recipeId)}/favorite/`, {
    method: "DELETE",
  });
}

export async function addToShoppingCart(
  recipeId: number,
): Promise<RecipeDetailOut> {
  return request<RecipeDetailOut>(
    `/api/v1/recipes/${String(recipeId)}/shopping_cart/`,
    { method: "POST" },
  );
}

export async function removeFromShoppingCart(recipeId: number): Promise<void> {
  return request<undefined>(
    `/api/v1/recipes/${String(recipeId)}/shopping_cart/`,
    { method: "DELETE" },
  );
}

export async function getRecipeLink(
  recipeId: number,
): Promise<Schemas["LinkOut"]> {
  return request<Schemas["LinkOut"]>(
    `/api/v1/recipes/${String(recipeId)}/get-link/`,
  );
}

export async function downloadShoppingCart(): Promise<{
  blob: Blob;
  filename: string;
}> {
  return requestBlob("/api/v1/recipes/download_shopping_cart/");
}
