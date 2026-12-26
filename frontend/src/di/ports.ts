import type { Ports as ApiPorts } from "../api";

export type Ports = ApiPorts;

export type AuthPort = Ports["auth"];
export type RecipesPort = Ports["recipes"];
export type UsersPort = Ports["users"];
export type SubscriptionsPort = Ports["subscriptions"];
export type IngredientsPort = Ports["ingredients"];
export type TagsPort = Ports["tags"];
export type UploadsPort = Ports["uploads"];
