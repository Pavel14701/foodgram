import { createContext } from "react";
import type { components } from "../api/generated/types";

type UserPrivateOut = components["schemas"]["UserPrivateOut"];

export const UserContext = createContext<Partial<UserPrivateOut>>({});
