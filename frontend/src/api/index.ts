import * as auth from "./adapters/auth";
import * as ingredients from "./adapters/ingredients";
import * as mailings from "./adapters/mailings";
import * as recipes from "./adapters/recipes";
import * as subscriptions from "./adapters/subscriptions";
import * as tags from "./adapters/tags";
import * as uploads from "./adapters/uploads";
import * as users from "./adapters/users";

export const api = {
  auth,
  ingredients,
  mailings,
  recipes,
  subscriptions,
  tags,
  uploads,
  users,
};

export {
  ApiError,
  ValidationError,
  UnauthorizedError,
  ForbiddenError,
  NotFoundError,
  ResponseValidationError,
  ServerError,
  authToken,
} from "./client";
export type { HttpMethod, RequestOptions } from "./client";
export type { UploadPurpose, AttachmentContentType } from "./adapters/uploads";
export {
  ATTACHMENT_IMAGE_CONTENT_TYPES,
  ATTACHMENT_VIDEO_CONTENT_TYPES,
  MAX_ATTACHMENT_IMAGE_BYTES,
  MAX_ATTACHMENT_VIDEO_BYTES,
  isVideoContentType,
} from "./adapters/uploads";
export type {
  ListRecipesParams,
  CreateRecipeInput,
  UpdateRecipeInput,
  RecipeBlockInput,
  RecipeBlockOut,
  RecipeGalleryItemOut,
  RecipeDetailOut,
  RecipeGalleryLayout,
  RecipeImageLayout,
  RecipeLayout,
} from "./adapters/recipes";
export { uploadKeyFromUrl } from "./adapters/recipes";
export type { ListUsersParams } from "./adapters/users";
export type {
  ListSubscriptionsParams,
  SubscribeParams,
} from "./adapters/subscriptions";
export type {
  SearchIngredientsParams,
  CreateIngredientInput,
} from "./adapters/ingredients";
export type { CreateTagInput } from "./adapters/tags";
export type {
  IngredientAlternativeOut,
  RecipeIngredientDetailOut,
  RecipeIngredientPayload,
} from "./adapters/recipes";
export type Ports = typeof api;
