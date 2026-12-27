import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { components } from "../../api/generated/types";
import { UserContext } from "../../contexts";
import { queryClient } from "../../di/QueryProvider";
import { renderWithQuery } from "../../test/query-test";

type UserPrivateOut = components["schemas"]["UserPrivateOut"];

const resendEmailConfirmMock = vi.fn();
const updateMeMock = vi.fn();

vi.mock("../../api", () => ({
  // configs/errors делает instanceof ApiError: стаб нужен в моке
  ApiError: class ApiError extends Error {},
  api: {
    auth: {
      resendEmailConfirm: (...args: unknown[]) =>
        resendEmailConfirmMock(...args),
    },
    users: {
      updateMe: (...args: unknown[]) => updateMeMock(...args),
    },
  },
}));

const { EmailSettings } = await import("./index");

const ApiErrorStub = (await import("../../api")).ApiError as unknown as new (
  message: string,
) => Error;

const MAILINGS = "Рассылки о новых рецептах";

function profile(overrides: Partial<UserPrivateOut>): Partial<UserPrivateOut> {
  return {
    id: 7,
    email: "me@example.com",
    email_confirmed: false,
    mailouts_enabled: false,
    ...overrides,
  };
}

function renderBlock(
  userContext: Partial<UserPrivateOut>,
  onProfileUpdate?: (patch: Partial<UserPrivateOut>) => void,
): void {
  renderWithQuery(
    <UserContext.Provider value={userContext}>
      <EmailSettings
        {...(onProfileUpdate !== undefined ? { onProfileUpdate } : {})}
      />
    </UserContext.Provider>,
  );
}

const updatedProfile = (mailouts: boolean): UserPrivateOut => ({
  id: 7,
  email: "me@example.com",
  username: "me",
  first_name: "Иван",
  last_name: "Иванов",
  is_subscribed: false,
  email_confirmed: true,
  mailouts_enabled: mailouts,
  avatar: null,
});

describe("EmailSettings (блок «Почта» в личном кабинете)", () => {
  beforeEach(() => {
    resendEmailConfirmMock.mockReset();
    updateMeMock.mockReset();
    queryClient.clear();
  });

  it("подтверждённая почта: статус без кнопки resend и без подсказки", () => {
    renderBlock(profile({ email_confirmed: true, mailouts_enabled: true }));
    expect(screen.getByText("Почта подтверждена")).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Отправить письмо ещё раз" }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByText("Подтвердите почту, чтобы получать рассылки"),
    ).not.toBeInTheDocument();
    expect(screen.getByText(MAILINGS)).toHaveClass("checkbox_active");
  });

  it("неподтверждённая: resend-кнопка, пилюля заблокирована, подсказка", async () => {
    renderBlock(profile({ email_confirmed: false, mailouts_enabled: false }));
    expect(screen.getByText("Почта не подтверждена")).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Отправить письмо ещё раз" }),
    ).toBeInTheDocument();
    expect(
      screen.getByText("Подтвердите почту, чтобы получать рассылки"),
    ).toBeInTheDocument();
    const pill = screen.getByText(MAILINGS);
    expect(pill).toHaveClass("pillDisabled");
    expect(pill).not.toHaveClass("checkbox_active");
    await userEvent.click(pill);
    expect(updateMeMock).not.toHaveBeenCalled();
  });

  it("resend 204: «Письмо отправлено» с email профиля", async () => {
    resendEmailConfirmMock.mockResolvedValue(undefined);
    renderBlock(profile({ email_confirmed: false }));
    await userEvent.click(
      screen.getByRole("button", { name: "Отправить письмо ещё раз" }),
    );
    expect(resendEmailConfirmMock).toHaveBeenCalledWith({
      email: "me@example.com",
    });
    expect(await screen.findByText("Письмо отправлено")).toBeInTheDocument();
  });

  it("resend 429: «Письмо уже отправлено, попробуйте через час», кнопка скрыта", async () => {
    resendEmailConfirmMock.mockRejectedValue(
      Object.assign(new ApiErrorStub("throttled"), { status: 429 }),
    );
    renderBlock(profile({ email_confirmed: false }));
    await userEvent.click(
      screen.getByRole("button", { name: "Отправить письмо ещё раз" }),
    );
    expect(
      await screen.findByText("Письмо уже отправлено, попробуйте через час"),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Отправить письмо ещё раз" }),
    ).not.toBeInTheDocument();
  });

  it("переключатель у подтверждённого: PATCH mailouts_enabled, патч кэша me() и колбэка", async () => {
    queryClient.setQueryData(
      ["user", "me"],
      profile({
        email_confirmed: true,
        mailouts_enabled: true,
      }),
    );
    updateMeMock.mockResolvedValue(updatedProfile(false));
    const profilePatches: Partial<UserPrivateOut>[] = [];
    renderBlock(
      profile({ email_confirmed: true, mailouts_enabled: true }),
      (patch) => {
        profilePatches.push(patch);
      },
    );

    await userEvent.click(screen.getByText(MAILINGS));

    expect(updateMeMock).toHaveBeenCalledWith({ mailouts_enabled: false });
    const me = queryClient.getQueryData<{ mailouts_enabled: boolean }>([
      "user",
      "me",
    ]);
    expect(me?.mailouts_enabled).toBe(false);
    expect(profilePatches).toEqual([updatedProfile(false)]);
    await screen.findByText(MAILINGS);
    expect(screen.getByText(MAILINGS)).not.toHaveClass("checkbox_active");
  });

  it("неподтверждённая с включёнными рассылками: пилюля активна, выключить можно", async () => {
    updateMeMock.mockResolvedValue(updatedProfile(false));
    renderBlock(profile({ email_confirmed: false, mailouts_enabled: true }));
    const pill = screen.getByText(MAILINGS);
    expect(pill).toHaveClass("checkbox_active");
    expect(pill).not.toHaveClass("pillDisabled");
    await userEvent.click(pill);
    expect(updateMeMock).toHaveBeenCalledWith({ mailouts_enabled: false });
  });

  it("ошибка PATCH показывается текстом рядом с пилюлей", async () => {
    updateMeMock.mockRejectedValue(new Error("Ошибка запроса"));
    renderBlock(profile({ email_confirmed: true, mailouts_enabled: false }));
    await userEvent.click(screen.getByText(MAILINGS));
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    // при ошибке состояние не меняется: пилюля остаётся выключенной
    expect(screen.getByText(MAILINGS)).not.toHaveClass("checkbox_active");
  });
});
