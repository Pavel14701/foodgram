import { authToken, request } from "../client";
import type { components } from "../generated/types";

type Schemas = components["schemas"];

export async function login(
  body: Schemas["LoginIn"],
): Promise<Schemas["TokenLoginOut"]> {
  const response = await request<Schemas["TokenLoginOut"]>(
    "/api/v1/auth/token/login/",
    { method: "POST", body, auth: false },
  );
  authToken.set(response.auth_token);
  return response;
}

export async function logout(): Promise<void> {
  try {
    await request<undefined>("/api/v1/auth/token/logout/", {
      method: "POST",
    });
  } finally {
    authToken.clear();
  }
}

export async function register(
  body: Schemas["UserCreateIn"],
): Promise<Schemas["UserPrivateOut"]> {
  return request<Schemas["UserPrivateOut"]>("/api/v1/users/", {
    method: "POST",
    body,
    auth: false,
  });
}

export async function getCurrentUser(): Promise<Schemas["UserPrivateOut"]> {
  return request<Schemas["UserPrivateOut"]>("/api/v1/users/me/");
}

export async function changePassword(
  body: Schemas["PasswordChangeIn"],
): Promise<void> {
  return request<undefined>("/api/v1/users/set_password/", {
    method: "POST",
    body,
  });
}

export async function resetPassword(
  body: Schemas["ResetPasswordIn"],
): Promise<void> {
  return request<undefined>("/api/v1/users/reset_password/", {
    method: "POST",
    body,
    auth: false,
  });
}

export async function resetPasswordConfirm(
  body: Schemas["ResetPasswordConfirmIn"],
): Promise<void> {
  return request<undefined>("/api/v1/users/reset_password/confirm/", {
    method: "POST",
    body,
    auth: false,
  });
}

export async function confirmEmail(
  body: Schemas["EmailConfirmIn"],
): Promise<void> {
  return request<undefined>("/api/v1/users/confirm_email/", {
    method: "POST",
    body,
    auth: false,
  });
}

export async function resendEmailConfirm(
  body: Schemas["ResendEmailConfirmIn"],
): Promise<void> {
  return request<undefined>("/api/v1/users/resend_email_confirm/", {
    method: "POST",
    body,
    auth: false,
  });
}
