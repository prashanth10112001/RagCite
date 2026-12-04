import {
  beforeEach,
  describe,
  expect,
  it,
  vi,
} from "vitest";

vi.mock("server-only", () => ({}));

const { cookiesMock } = vi.hoisted(() => ({
  cookiesMock: vi.fn(),
}));

vi.mock("next/headers", () => ({
  cookies: cookiesMock,
}));

import {
  apiError,
  backendUrl,
  getSessionToken,
  isTrustedOrigin,
  SESSION_COOKIE,
  sessionCookieOptions,
} from "@/lib/server";

beforeEach(() => {
  vi.stubEnv(
    "BACKEND_URL",
    "http://127.0.0.1:8000",
  );

  vi.stubEnv(
    "APP_ORIGIN",
    "http://localhost:3000",
  );

  vi.stubEnv("SESSION_COOKIE_SECURE", "false");
  vi.stubEnv("SESSION_MAX_AGE_SECONDS", "3600");

  cookiesMock.mockReset();
});

describe("backendUrl", () => {
  it("constructs a backend URL", () => {
    expect(
      backendUrl("/api/workspaces"),
    ).toBe(
      "http://127.0.0.1:8000/api/workspaces",
    );
  });

  it("removes trailing slashes", () => {
    vi.stubEnv(
      "BACKEND_URL",
      "http://127.0.0.1:8000///",
    );

    expect(backendUrl("/health")).toBe(
      "http://127.0.0.1:8000/health",
    );
  });

  it("rejects a missing backend URL", () => {
    vi.stubEnv("BACKEND_URL", "");

    expect(() => backendUrl("/health")).toThrow(
      "BACKEND_URL is not configured",
    );
  });
});

describe("session cookies", () => {
  it("uses the expected session cookie name", () => {
    expect(SESSION_COOKIE).toBe("ragcite_session");
  });

  it("uses HttpOnly and SameSite Strict", () => {
    expect(sessionCookieOptions()).toEqual({
      httpOnly: true,
      secure: false,
      sameSite: "strict",
      path: "/",
      maxAge: 3600,
    });
  });

  it("supports secure production cookies", () => {
    vi.stubEnv("SESSION_COOKIE_SECURE", "true");

    expect(sessionCookieOptions().secure).toBe(true);
  });

  it("reads the configured cookie lifetime", () => {
    vi.stubEnv("SESSION_MAX_AGE_SECONDS", "1800");

    expect(sessionCookieOptions().maxAge).toBe(1800);
  });

  it("retrieves the session token", async () => {
    cookiesMock.mockResolvedValue({
      get: vi.fn().mockReturnValue({
        value: "test-session",
      }),
    });

    expect(await getSessionToken()).toBe(
      "test-session",
    );
  });

  it("handles missing session cookies", async () => {
    cookiesMock.mockResolvedValue({
      get: vi.fn().mockReturnValue(undefined),
    });

    expect(await getSessionToken()).toBeUndefined();
  });
});

describe("isTrustedOrigin", () => {
  it("accepts the configured origin", () => {
    expect(
      isTrustedOrigin(
        new Request("http://localhost:3000", {
          headers: {
            Origin: "http://localhost:3000",
          },
        }),
      ),
    ).toBe(true);
  });

  it("rejects a foreign origin", () => {
    expect(
      isTrustedOrigin(
        new Request("http://localhost:3000", {
          headers: {
            Origin: "https://untrusted.example",
          },
        }),
      ),
    ).toBe(false);
  });

  it("rejects a missing origin", () => {
    expect(
      isTrustedOrigin(
        new Request("http://localhost:3000"),
      ),
    ).toBe(false);
  });

  it("rejects missing origin configuration", () => {
    vi.stubEnv("APP_ORIGIN", "");

    expect(
      isTrustedOrigin(
        new Request("http://localhost:3000", {
          headers: {
            Origin: "http://localhost:3000",
          },
        }),
      ),
    ).toBe(false);
  });
});

it("creates a structured API error", async () => {
  const response = apiError("Forbidden", 403);

  expect(response.status).toBe(403);

  expect(await response.json()).toEqual({
    detail: "Forbidden",
  });
});