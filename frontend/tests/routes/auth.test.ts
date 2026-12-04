import {
  beforeEach,
  expect,
  it,
  vi,
} from "vitest";

vi.mock("server-only", () => ({}));

import { POST as login } from "@/app/api/auth/login/route";
import { POST as logout } from "@/app/api/auth/logout/route";

const fetchMock = vi.fn<typeof fetch>();

const ORIGIN = "http://localhost:3000";

beforeEach(() => {
  fetchMock.mockReset();

  vi.stubGlobal("fetch", fetchMock);

  vi.stubEnv("APP_ORIGIN", ORIGIN);
  vi.stubEnv(
    "BACKEND_URL",
    "http://127.0.0.1:8000",
  );

  vi.stubEnv("SESSION_COOKIE_SECURE", "false");
  vi.stubEnv("SESSION_MAX_AGE_SECONDS", "3600");
});

function loginRequest(
  origin = ORIGIN,
  body: unknown = {
    email: "test@example.com",
    password: "test-password",
  },
) {
  return new Request(
    `${ORIGIN}/api/auth/login`,
    {
      method: "POST",
      headers: {
        Origin: origin,
        "Content-Type": "application/json",
      },
      body: JSON.stringify(body),
    },
  );
}

it("sets an HttpOnly session cookie", async () => {
  fetchMock.mockResolvedValue(
    Response.json({
      access_token: "test-access-token",
      token_type: "bearer",
    }),
  );

  const response = await login(loginRequest());

  expect(response.status).toBe(200);

  expect(await response.json()).toEqual({
    authenticated: true,
  });

  const cookie =
    response.headers.get("set-cookie") ?? "";

  expect(cookie).toContain(
    "ragcite_session=test-access-token",
  );

  expect(cookie.toLowerCase()).toContain("httponly");
  expect(cookie.toLowerCase()).toContain("samesite=strict");
  expect(cookie).toContain("Max-Age=3600");

  const [url, options] = fetchMock.mock.calls[0];

  expect(url).toBe(
    "http://127.0.0.1:8000/api/auth/login",
  );

  expect(
    String(options?.body),
  ).toContain("username=test%40example.com");
});

it("rejects an untrusted login origin", async () => {
  const response = await login(
    loginRequest("https://untrusted.example"),
  );

  expect(response.status).toBe(403);
  expect(fetchMock).not.toHaveBeenCalled();
});

it("rejects invalid credential types", async () => {
  const response = await login(
    loginRequest(ORIGIN, {
      email: 123,
      password: "password",
    }),
  );

  expect(response.status).toBe(400);
  expect(fetchMock).not.toHaveBeenCalled();
});

it("propagates authentication failure", async () => {
  fetchMock.mockResolvedValue(
    Response.json(
      { detail: "Invalid credentials" },
      { status: 401 },
    ),
  );

  const response = await login(loginRequest());

  expect(response.status).toBe(401);
  expect(response.headers.has("set-cookie")).toBe(false);
});

it("forwards authentication rate limits", async () => {
  fetchMock.mockResolvedValue(
    Response.json(
      { detail: "Too many requests" },
      {
        status: 429,
        headers: {
          "Retry-After": "30",
        },
      },
    ),
  );

  const response = await login(loginRequest());

  expect(response.status).toBe(429);

  expect(
    response.headers.get("retry-after"),
  ).toBe("30");
});

it("rejects malformed authentication responses", async () => {
  fetchMock.mockResolvedValue(
    Response.json({ authenticated: true }),
  );

  const response = await login(loginRequest());

  expect(response.status).toBe(502);
});

it("handles backend unavailability", async () => {
  fetchMock.mockRejectedValue(
    new Error("Connection refused"),
  );

  const response = await login(loginRequest());

  expect(response.status).toBe(503);
});

it("clears the session during logout", async () => {
  const response = await logout(
    new Request(`${ORIGIN}/api/auth/logout`, {
      method: "POST",
      headers: { Origin: ORIGIN },
    }),
  );

  expect(response.status).toBe(200);

  expect(
    response.headers.get("set-cookie"),
  ).toContain("Max-Age=0");
});

it("rejects an untrusted logout origin", async () => {
  const response = await logout(
    new Request(`${ORIGIN}/api/auth/logout`, {
      method: "POST",
      headers: {
        Origin: "https://untrusted.example",
      },
    }),
  );

  expect(response.status).toBe(403);
});