import { describe, expect, it } from "vitest";
import { makeQueryClient } from "./QueryProvider";
import {
  invalidateFlagDependentQueries,
  patchMeProfile,
  queryKeys,
} from "./query-cache";
import type { components } from "../api/generated/types";

type UserPrivateOut = components["schemas"]["UserPrivateOut"];

/** Полный закрытый профиль (форма UserPrivateOut). */
const me: UserPrivateOut = {
  id: 7,
  email: "me@example.com",
  username: "me",
  first_name: "Иван",
  last_name: "Иванов",
  is_subscribed: false,
  email_confirmed: false,
  mailouts_enabled: true,
  avatar: null,
};

/** Пустой ответ спискового эндпоинта (форма PaginatedRecipeOut). */
const emptyList = { count: 0, page: { object_list: [] } };

describe("invalidateFlagDependentQueries", () => {
  it("«Добавить в покупки»: корзина и список избранного невалидированы (регрессия «/cart пуст, пока не перезагрузишь страницу»)", () => {
    const client = makeQueryClient();
    client.setQueryData(queryKeys.cart(), emptyList);
    client.setQueryData(
      queryKeys.recipes({ page: 1, is_favorited: 1 }),
      emptyList,
    );
    // свежеуложенные данные ещё считаются валидными
    expect(client.getQueryState(queryKeys.cart())?.isInvalidated).toBe(false);
    expect(
      client.getQueryState(queryKeys.recipes({ page: 1, is_favorited: 1 }))
        ?.isInvalidated,
    ).toBe(false);

    invalidateFlagDependentQueries(client, { is_in_shopping_cart: true });

    expect(client.getQueryState(queryKeys.cart())?.isInvalidated).toBe(true);
    expect(
      client.getQueryState(queryKeys.recipes({ page: 1, is_favorited: 1 }))
        ?.isInvalidated,
    ).toBe(true);
  });

  it("«В избранное»: список избранного невалидирован, корзина не трогается", () => {
    const client = makeQueryClient();
    client.setQueryData(queryKeys.cart(), emptyList);
    client.setQueryData(
      queryKeys.recipes({ page: 1, is_favorited: 1 }),
      emptyList,
    );

    invalidateFlagDependentQueries(client, { is_favorited: true });

    expect(client.getQueryState(queryKeys.cart())?.isInvalidated).toBe(false);
    expect(
      client.getQueryState(queryKeys.recipes({ page: 1, is_favorited: 1 }))
        ?.isInvalidated,
    ).toBe(true);
  });

  it("обычный список и список автора не рефетчатся (флажки уже пропатчены)", () => {
    const client = makeQueryClient();
    const plainKey = queryKeys.recipes({ page: 1 });
    const authorKey = queryKeys.recipes({ page: 2, author: 7 });
    client.setQueryData(plainKey, emptyList);
    client.setQueryData(authorKey, emptyList);

    invalidateFlagDependentQueries(client, { is_in_shopping_cart: true });

    expect(client.getQueryState(plainKey)?.isInvalidated).toBe(false);
    expect(client.getQueryState(authorKey)?.isInvalidated).toBe(false);
  });
});

describe("patchMeProfile", () => {
  it("патчит кэшированный me(), остальные поля сохраняются", () => {
    const client = makeQueryClient();
    client.setQueryData(queryKeys.me(), me);

    patchMeProfile(client, { email_confirmed: true });

    const updated = client.getQueryData<UserPrivateOut>(queryKeys.me());
    expect(updated?.email_confirmed).toBe(true);
    expect(updated?.mailouts_enabled).toBe(true);
    expect(updated?.id).toBe(7);
    expect(updated?.email).toBe("me@example.com");
  });

  it("частичный патч поверх предыдущего (подтверждение + рассылки)", () => {
    const client = makeQueryClient();
    client.setQueryData(queryKeys.me(), me);

    patchMeProfile(client, { email_confirmed: true });
    patchMeProfile(client, { mailouts_enabled: false });

    const updated = client.getQueryData<UserPrivateOut>(queryKeys.me());
    expect(updated?.email_confirmed).toBe(true);
    expect(updated?.mailouts_enabled).toBe(false);
  });

  it("если профиля в кэше нет: ключ не создаётся (аноним)", () => {
    const client = makeQueryClient();

    patchMeProfile(client, { mailouts_enabled: false });

    expect(client.getQueryData(queryKeys.me())).toBeUndefined();
  });
});
