import { QueryClientProvider } from "@tanstack/react-query";
import type { DefaultOptions } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import type { ReactElement } from "react";
import { makeQueryClient } from "../di/QueryProvider";

/** Свежий QueryClient (retry: false) на каждый тест — изоляция кэша. */
export function renderWithQuery(
  ui: ReactElement,
  options?: DefaultOptions,
): ReturnType<typeof render> {
  const client = makeQueryClient({
    queries: { retry: false },
    ...options,
  });
  return render(
    <QueryClientProvider client={client}>{ui}</QueryClientProvider>,
  );
}
