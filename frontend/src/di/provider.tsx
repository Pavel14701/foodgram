import { createContext, useContext, useMemo } from "react";
import type { ReactElement, ReactNode } from "react";
import { api } from "../api";
import type { Ports } from "./ports";

const PortsContext = createContext<Ports | null>(null);

export interface PortsProviderProps {
  ports?: Ports;
  children: ReactNode;
}

export function PortsProvider({
  ports,
  children,
}: PortsProviderProps): ReactElement {
  const value = useMemo<Ports>(() => ports ?? api, [ports]);
  return (
    <PortsContext.Provider value={value}>{children}</PortsContext.Provider>
  );
}

export function usePorts(): Ports {
  const value = useContext(PortsContext);
  if (value === null) {
    throw new Error("usePorts must be used inside <PortsProvider>");
  }
  return value;
}

export function useAuth(): Ports["auth"] {
  return usePorts().auth;
}

export function useRecipes(): Ports["recipes"] {
  return usePorts().recipes;
}

export function useUsers(): Ports["users"] {
  return usePorts().users;
}

export function useSubscriptions(): Ports["subscriptions"] {
  return usePorts().subscriptions;
}

export function useIngredients(): Ports["ingredients"] {
  return usePorts().ingredients;
}

export function useTags(): Ports["tags"] {
  return usePorts().tags;
}

export function useUploads(): Ports["uploads"] {
  return usePorts().uploads;
}
