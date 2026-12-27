import { beforeEach, describe, expect, it, vi } from "vitest";

const requestMock = vi.fn();
const setTokenMock = vi.fn();
const clearTokenMock = vi.fn();

vi.mock("../client", () => ({
  authToken: {
    get: vi.fn(),
    set: (...args: unknown[]) => setTokenMock(...args),
    clear: () => clearTokenMock(),
  },
  request: (...args: unknown[]) => requestMock(...args),
}));

const {
  changePassword,
  confirmEmail,
  login,
  logout,
  register,
  resendEmailConfirm,
  resetPassword,
  resetPasswordConfirm,
} = await import("./auth");

describe("auth adapter", () => {
  beforeEach(() => {
    requestMock.mockReset();
    setTokenMock.mockReset();
    clearTokenMock.mockReset();
  });

  it("login сохраняет токен", async () => {
    requestMock.mockResolvedValue({ auth_token: "abc123" });
    await login({ email: "me@example.com", password: "secret" });
    const [path, options] = requestMock.mock.calls[0] as [
      string,
      { method: string; auth: boolean },
    ];
    expect(path).toBe("/api/v1/auth/token/login/");
    expect(options.method).toBe("POST");
    expect(options.auth).toBe(false);
    expect(setTokenMock).toHaveBeenCalledWith("abc123");
  });

  it("logout всегда очищает токен, даже при ошибке сети", async () => {
    requestMock.mockRejectedValue(new Error("offline"));
    await expect(logout()).rejects.toThrow("offline");
    expect(clearTokenMock).toHaveBeenCalledTimes(1);
  });

  it("register: POST /api/users/ без авторизации", async () => {
    requestMock.mockResolvedValue({ id: 1 });
    await register({
      email: "me@example.com",
      password: "secret",
      username: "me",
      first_name: "Иван",
      last_name: "Иванов",
    });
    const [path, options] = requestMock.mock.calls[0] as [
      string,
      { method: string; auth: boolean },
    ];
    expect(path).toBe("/api/v1/users/");
    expect(options.method).toBe("POST");
    expect(options.auth).toBe(false);
  });

  it("resetPassword: публичный эндпоинт", async () => {
    requestMock.mockResolvedValue(undefined);
    await resetPassword({ email: "me@example.com" });
    const [path, options] = requestMock.mock.calls[0] as [
      string,
      { auth: boolean },
    ];
    expect(path).toBe("/api/v1/users/reset_password/");
    expect(options.auth).toBe(false);
  });

  it("changePassword требует авторизацию", async () => {
    requestMock.mockResolvedValue(undefined);
    await changePassword({ current_password: "a", new_password: "b" });
    const [path, options] = requestMock.mock.calls[0] as [
      string,
      { method: string; auth?: boolean },
    ];
    expect(path).toBe("/api/v1/users/set_password/");
    expect(options.method).toBe("POST");
    expect(options.auth).toBeUndefined();
  });

  it("confirmEmail: публичный POST с токеном из письма", async () => {
    requestMock.mockResolvedValue(undefined);
    await confirmEmail({ token: "abc" });
    const [path, options] = requestMock.mock.calls[0] as [
      string,
      { method: string; body: { token: string }; auth: boolean },
    ];
    expect(path).toBe("/api/v1/users/confirm_email/");
    expect(options.method).toBe("POST");
    expect(options.body.token).toBe("abc");
    expect(options.auth).toBe(false);
  });

  it("resendEmailConfirm: публичный POST с email", async () => {
    requestMock.mockResolvedValue(undefined);
    await resendEmailConfirm({ email: "me@example.com" });
    const [path, options] = requestMock.mock.calls[0] as [
      string,
      { method: string; body: { email: string }; auth: boolean },
    ];
    expect(path).toBe("/api/v1/users/resend_email_confirm/");
    expect(options.method).toBe("POST");
    expect(options.body.email).toBe("me@example.com");
    expect(options.auth).toBe(false);
  });

  it("resetPasswordConfirm: публичный POST с токеном и новым паролем", async () => {
    requestMock.mockResolvedValue(undefined);
    await resetPasswordConfirm({ token: "abc", new_password: "parol_5678" });
    const [path, options] = requestMock.mock.calls[0] as [
      string,
      {
        method: string;
        body: { token: string; new_password: string };
        auth: boolean;
      },
    ];
    expect(path).toBe("/api/v1/users/reset_password/confirm/");
    expect(options.method).toBe("POST");
    expect(options.body).toEqual({ token: "abc", new_password: "parol_5678" });
    expect(options.auth).toBe(false);
  });
});
