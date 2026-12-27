import { beforeEach, describe, expect, it, vi } from "vitest";

const requestMock = vi.fn();
const setTokenMock = vi.fn();
const clearTokenMock = vi.fn();
const uploadImageMock = vi.fn();

vi.mock("../client", () => ({
  authToken: {
    get: vi.fn(),
    set: (...args: unknown[]) => setTokenMock(...args),
    clear: () => clearTokenMock(),
  },
  request: (...args: unknown[]) => requestMock(...args),
}));

vi.mock("./uploads", () => ({
  uploadImage: (...args: unknown[]) => uploadImageMock(...args),
}));

const { deleteAvatar, getUser, listUsers, updateAvatar, updateMe } =
  await import("./users");

describe("users adapter", () => {
  beforeEach(() => {
    requestMock.mockReset();
    setTokenMock.mockReset();
    clearTokenMock.mockReset();
    uploadImageMock.mockReset();
  });

  it("getUser: GET /api/v1/users/{id}/", async () => {
    requestMock.mockResolvedValue({ id: 5 });
    await getUser(5);
    expect(requestMock).toHaveBeenCalledWith("/api/v1/users/5/");
  });

  it("listUsers: page/limit собираются в query", async () => {
    requestMock.mockResolvedValue({ count: 0 });
    await listUsers({ page: 1, limit: 6 });
    expect(requestMock).toHaveBeenCalledWith("/api/v1/users/?page=1&limit=6");
  });

  it("updateAvatar: presign через uploadImage, затем PUT avatar_key", async () => {
    uploadImageMock.mockResolvedValue({ object_key: "avatars/x.png" });
    requestMock.mockResolvedValue({ id: 1 });
    await updateAvatar(new File([], "a.png"));
    expect(uploadImageMock).toHaveBeenCalledWith(expect.any(File), "avatar");
    const [path, options] = requestMock.mock.calls[0] as [
      string,
      { method: string; body: { avatar_key: string } },
    ];
    expect(path).toBe("/api/v1/users/me/avatar/");
    expect(options.method).toBe("PUT");
    expect(options.body.avatar_key).toBe("avatars/x.png");
  });

  it("deleteAvatar: DELETE /api/v1/users/me/avatar/", async () => {
    requestMock.mockResolvedValue(undefined);
    await deleteAvatar();
    const [path, options] = requestMock.mock.calls[0] as [
      string,
      { method: string },
    ];
    expect(path).toBe("/api/v1/users/me/avatar/");
    expect(options.method).toBe("DELETE");
  });

  it("updateMe: PATCH /api/v1/users/me/ возвращает личный профиль", async () => {
    requestMock.mockResolvedValue({
      id: 1,
      email_confirmed: true,
      mailouts_enabled: false,
    });
    const updated = await updateMe({ mailouts_enabled: false });
    const [path, options] = requestMock.mock.calls[0] as [
      string,
      { method: string; body: { mailouts_enabled: boolean } },
    ];
    expect(path).toBe("/api/v1/users/me/");
    expect(options.method).toBe("PATCH");
    expect(options.body).toEqual({ mailouts_enabled: false });
    expect(updated.mailouts_enabled).toBe(false);
  });
});
