import * as auth from "./adapters/auth";
import * as ingredients from "./adapters/ingredients";
import * as recipes from "./adapters/recipes";
import * as subscriptions from "./adapters/subscriptions";
import * as tags from "./adapters/tags";
import * as uploads from "./adapters/uploads";
import * as users from "./adapters/users";

export const api = {
  auth,
  ingredients,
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
export type { UploadPurpose } from "./adapters/uploads";
export type {
  ListRecipesParams,
  CreateRecipeInput,
  UpdateRecipeInput,
} from "./adapters/recipes";
export type { ListUsersParams } from "./adapters/users";
export type {
  ListSubscriptionsParams,
  SubscribeParams,
} from "./adapters/subscriptions";
export type { SearchIngredientsParams } from "./adapters/ingredients";
export type Ports = typeof api;
