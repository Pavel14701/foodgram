import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { DefaultOptions } from "@tanstack/react-query";
import type { ReactElement, ReactNode } from "react";

/** Фабрика для тестов и singleton ниже — дефолты по утверждённой схеме. */
export function makeQueryClient(overrides?: DefaultOptions): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        refetchOnWindowFocus: false,
        retry: 1,
        staleTime: 30_000,
        ...overrides?.queries,
      },
      mutations: { ...overrides?.mutations },
    },
  });
}

export const queryClient = makeQueryClient();

export function QueryProvider({
  children,
}: {
  children: ReactNode;
}): ReactElement {
  return (
    <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
  );
}

export default QueryProvider;
