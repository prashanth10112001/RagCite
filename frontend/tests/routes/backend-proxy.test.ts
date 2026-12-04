import {
  beforeEach,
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
  GET,
  POST,
  DELETE,
} from "@/app/api/backend/[...path]/route";

import { WORKSPACE_ID } from "../fixtures";

const ORIGIN = "http://localhost:3000";

const fetchMock = vi.fn<typeof fetch>();

function session(token?: string) {
  cookiesMock.mockResolvedValue({
    get: vi.fn().mockReturnValue(
      token ? { value: token } : undefined,
    ),
  });
}

function context(...path: string[]) {
  return {
    params: Promise.resolve({ path }),
  };
}

function request(
  method: string,
  body?: string,
  headers: Record<string, string> = {},
) {
  return new Request(
    `${ORIGIN}/api/backend`,
    {
      method,
      headers: {
        Origin: ORIGIN,
        "Content-Type": "application/json",
        ...headers,
      },
      body,
    },
  );
}

beforeEach(() => {
  fetchMock.mockReset();
  cookiesMock.mockReset();

  vi.stubGlobal("fetch", fetchMock);

  vi.stubEnv("APP_ORIGIN", ORIGIN);

  vi.stubEnv(
    "BACKEND_URL",
    "http://127.0.0.1:8000",
  );

  vi.stubEnv("SESSION_COOKIE_SECURE", "false");

  session("test-session-token");
});

it("forwards authorized workspace requests", async () => {
  fetchMock.mockResolvedValue(
    Response.json([]),
  );

  const response = await GET(
    request("GET"),
    context("workspaces"),
  );

  expect(response.status).toBe(200);

  const [url, options] = fetchMock.mock.calls[0];

  expect(url).toBe(
    "http://127.0.0.1:8000/api/workspaces",
  );

  expect(
    new Headers(options?.headers).get("authorization"),
  ).toBe("Bearer test-session-token");
});

it("rejects unauthenticated protected requests", async () => {
  session();

  const response = await GET(
    request("GET"),
    context("workspaces"),
  );

  expect(response.status).toBe(401);
  expect(fetchMock).not.toHaveBeenCalled();
});

it.each([
  ["admin"],
  ["health"],
  ["auth", "login"],
  ["workspaces", "invalid-id"],
  ["..", "admin"],
])("blocks disallowed endpoints", async (...path) => {
  const response = await GET(
    request("GET"),
    context(...path),
  );

  expect(response.status).toBe(404);
  expect(fetchMock).not.toHaveBeenCalled();
});

it("permits registration without a session", async () => {
  session();

  fetchMock.mockResolvedValue(
    Response.json(
      { email: "test@example.com" },
      { status: 201 },
    ),
  );

  const response = await POST(
    request(
      "POST",
      JSON.stringify({
        email: "test@example.com",
        password: "test-password",
      }),
    ),
    context("auth", "register"),
  );

  expect(response.status).toBe(201);

  const [, options] = fetchMock.mock.calls[0];

  expect(
    new Headers(options?.headers).has("authorization"),
  ).toBe(false);
});

it("rejects cross-origin mutations", async () => {
  const response = await POST(
    request(
      "POST",
      '{"name":"Testing"}',
      {
        Origin: "https://untrusted.example",
      },
    ),
    context("workspaces"),
  );

  expect(response.status).toBe(403);
  expect(fetchMock).not.toHaveBeenCalled();
});

it("rejects requests with oversized declared bodies", async () => {
  const response = await POST(
    request(
      "POST",
      "{}",
      { "Content-Length": "70000" },
    ),
    context("workspaces"),
  );

  expect(response.status).toBe(413);
  expect(fetchMock).not.toHaveBeenCalled();
});

it("rejects actual oversized bodies", async () => {
  const response = await POST(
    request("POST", "x".repeat(65537)),
    context("workspaces"),
  );

  expect(response.status).toBe(413);
  expect(fetchMock).not.toHaveBeenCalled();
});

it("forwards JSON request bodies", async () => {
  fetchMock.mockResolvedValue(
    Response.json(
      { name: "Testing" },
      { status: 201 },
    ),
  );

  const body = '{"name":"Testing"}';

  const response = await POST(
    request("POST", body),
    context("workspaces"),
  );

  expect(response.status).toBe(201);

  const [, options] = fetchMock.mock.calls[0];

  expect(
    new TextDecoder().decode(
      options?.body as ArrayBuffer,
    ),
  ).toBe(body);
});

it("does not trust browser-supplied authorization", async () => {
  fetchMock.mockResolvedValue(
    Response.json([]),
  );

  await GET(
    request("GET", undefined, {
      Authorization: "Bearer forged-token",
    }),
    context("workspaces"),
  );

  const [, options] = fetchMock.mock.calls[0];

  expect(
    new Headers(options?.headers).get("authorization"),
  ).toBe("Bearer test-session-token");
});

it("clears expired sessions", async () => {
  fetchMock.mockResolvedValue(
    Response.json(
      { detail: "Expired token" },
      { status: 401 },
    ),
  );

  const response = await GET(
    request("GET"),
    context("workspaces"),
  );

  expect(response.status).toBe(401);

  expect(
    response.headers.get("set-cookie"),
  ).toContain("Max-Age=0");
});

it("forwards rate limit and request ID headers", async () => {
  fetchMock.mockResolvedValue(
    Response.json(
      { detail: "Too many requests" },
      {
        status: 429,
        headers: {
          "Retry-After": "30",
          "X-Request-ID": "request-123",
        },
      },
    ),
  );

  const response = await GET(
    request("GET"),
    context("workspaces"),
  );

  expect(
    response.headers.get("retry-after"),
  ).toBe("30");

  expect(
    response.headers.get("x-request-id"),
  ).toBe("request-123");
});

it("preserves SSE responses", async () => {
  const stream =
    'data: {"type":"token","text":"Hello"}\n\n';

  fetchMock.mockResolvedValue(
    new Response(stream, {
      headers: {
        "Content-Type": "text/event-stream",
      },
    }),
  );

  const response = await POST(
    request(
      "POST",
      '{"question":"Hello"}',
    ),
    context("workspaces", WORKSPACE_ID, "chat"),
  );

  expect(
    response.headers.get("content-type"),
  ).toContain("text/event-stream");

  expect(
    response.headers.get("x-accel-buffering"),
  ).toBe("no");

  expect(await response.text()).toBe(stream);

  const [, options] = fetchMock.mock.calls[0];

  expect(
    new Headers(options?.headers).get("accept"),
  ).toBe("text/event-stream");
});

it("preserves empty deletion responses", async () => {
  fetchMock.mockResolvedValue(
    new Response(null, { status: 204 }),
  );

  const response = await DELETE(
    request("DELETE"),
    context("workspaces", WORKSPACE_ID),
  );

  expect(response.status).toBe(204);
  expect(await response.text()).toBe("");
});

it("handles unreachable backend services", async () => {
  fetchMock.mockRejectedValue(
    new Error("Connection failed"),
  );

  const response = await GET(
    request("GET"),
    context("workspaces"),
  );

  expect(response.status).toBe(503);

  expect(await response.json()).toEqual({
    detail: "Backend service unavailable",
  });
});