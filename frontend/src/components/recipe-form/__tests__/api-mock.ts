import { vi } from "vitest";

/**
 * Общий мок src/api для тестов RecipeForm: фабрика vi.mock в каждом
 * тестовом файле возвращает apiModule, а сами vi.fn() настраиваются
 * в beforeEach конкретного файла.
 */
export const listTagsMock = vi.fn();
export const createTagMock = vi.fn();
export const listRecipesMock = vi.fn();
export const searchIngredientsMock = vi.fn();
export const createIngredientMock = vi.fn();
export const createRecipeMock = vi.fn();
export const updateRecipeMock = vi.fn();
export const deleteRecipeMock = vi.fn();
export const getRecipeMock = vi.fn();
export const uploadAttachmentMock = vi.fn();

export const apiModule = {
  // configs/errors делает instanceof ApiError: стаб нужен в моке
  ApiError: class ApiError extends Error {},
  ATTACHMENT_IMAGE_CONTENT_TYPES: [
    "image/jpeg",
    "image/png",
    "image/webp",
    "image/avif",
  ],
  ATTACHMENT_VIDEO_CONTENT_TYPES: ["video/mp4", "video/webm"],
  MAX_ATTACHMENT_IMAGE_BYTES: 10 * 1024 * 1024,
  MAX_ATTACHMENT_VIDEO_BYTES: 100 * 1024 * 1024,
  isVideoContentType: (candidate: string) =>
    candidate === "video/mp4" || candidate === "video/webm",
  uploadKeyFromUrl: (url: string) => {
    try {
      return new URL(url).pathname.replace(/^\/+/, "");
    } catch {
      return null;
    }
  },
  api: {
    tags: {
      listTags: () => listTagsMock(),
      createTag: (...args: unknown[]) => createTagMock(...args),
    },
    ingredients: {
      searchIngredients: (...args: unknown[]) =>
        searchIngredientsMock(...args),
      createIngredient: (...args: unknown[]) => createIngredientMock(...args),
    },
    uploads: {
      uploadAttachment: (...args: unknown[]) => uploadAttachmentMock(...args),
    },
    recipes: {
      listRecipes: (...args: unknown[]) => listRecipesMock(...args),
      createRecipe: (...args: unknown[]) => createRecipeMock(...args),
      updateRecipe: (...args: unknown[]) => updateRecipeMock(...args),
      getRecipe: (...args: unknown[]) => getRecipeMock(...args),
      deleteRecipe: (...args: unknown[]) => deleteRecipeMock(...args),
    },
  },
};
