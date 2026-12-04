import {
  beforeEach,
  describe,
  expect,
  it,
  vi,
} from "vitest";

import {
  api,
  ApiError,
  ensureSuccess,
} from "@/lib/api";

import {
  WORKSPACE_ID,
  DOCUMENT_ID,
  CONVERSATION_ID,
} from "../fixtures";

const fetchMock = vi.fn<typeof fetch>();

beforeEach(() => {
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
});

describe("ensureSuccess", () => {
  it("preserves a successful response", async () => {
    const response = Response.json({ ok: true });

    expect(
      await ensureSuccess(response),
    ).toBe(response);
  });

  it("preserves the backend error detail", async () => {
    const response = Response.json(
      { detail: "Workspace not found" },
      {
        status: 404,
        headers: {
          "X-Request-ID": "request-123",
        },
      },
    );

    await expect(
      ensureSuccess(response),
    ).rejects.toMatchObject({
      name: "ApiError",
      status: 404,
      message: "Workspace not found",
      requestId: "request-123",
    });
  });

  it("preserves Retry-After", async () => {
    const response = Response.json(
      { detail: "Too many requests" },
      {
        status: 429,
        headers: {
          "Retry-After": "30",
        },
      },
    );

    await expect(
      ensureSuccess(response),
    ).rejects.toMatchObject({
      status: 429,
      retryAfter: "30",
    });
  });

  it("joins validation error messages", async () => {
    const response = Response.json(
      {
        detail: [
          { msg: "Invalid email" },
          { msg: "Password too short" },
        ],
      },
      { status: 422 },
    );

    await expect(
      ensureSuccess(response),
    ).rejects.toThrow(
      "Invalid email; Password too short",
    );
  });

  it("handles non-JSON errors", async () => {
    const response = new Response(
      "Service unavailable",
      { status: 503 },
    );

    await expect(
      ensureSuccess(response),
    ).rejects.toThrow("Request failed (503)");
  });

  it("handles missing error detail", async () => {
    await expect(
      ensureSuccess(
        Response.json({}, { status: 400 }),
      ),
    ).rejects.toThrow("Request failed");
  });

  it("creates an ApiError for unauthorized requests", async () => {
    await expect(
      ensureSuccess(
        Response.json(
          { detail: "Unauthorized" },
          { status: 401 },
        ),
      ),
    ).rejects.toBeInstanceOf(ApiError);
  });
});

describe("api", () => {
  it("logs in using the local auth endpoint", async () => {
    fetchMock.mockResolvedValue(
      Response.json({ authenticated: true }),
    );

    await api.login(
      "test@example.com",
      "test-password",
    );

    expect(fetchMock).toHaveBeenCalledWith(
      "/api/auth/login",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({
          email: "test@example.com",
          password: "test-password",
        }),
      }),
    );
  });

  it("logs out using POST", async () => {
    fetchMock.mockResolvedValue(
      Response.json({ authenticated: false }),
    );

    await api.logout();

    expect(fetchMock).toHaveBeenCalledWith(
      "/api/auth/logout",
      { method: "POST" },
    );
  });

  it("lists workspaces without caching", async () => {
    fetchMock.mockResolvedValue(
      Response.json([]),
    );

    expect(await api.listWorkspaces()).toEqual([]);

    expect(fetchMock).toHaveBeenCalledWith(
      "/api/backend/workspaces",
      expect.objectContaining({
        cache: "no-store",
      }),
    );
  });

  it("creates a workspace with JSON", async () => {
    fetchMock.mockResolvedValue(
      Response.json({
        id: WORKSPACE_ID,
        name: "Testing",
      }),
    );

    await api.createWorkspace("Testing");

    const [url, options] = fetchMock.mock.calls[0];

    expect(url).toBe("/api/backend/workspaces");
    expect(options?.method).toBe("POST");

    expect(
      new Headers(options?.headers).get("content-type"),
    ).toBe("application/json");

    expect(options?.body).toBe(
      JSON.stringify({ name: "Testing" }),
    );
  });

  it("handles a 204 deletion response", async () => {
    fetchMock.mockResolvedValue(
      new Response(null, { status: 204 }),
    );

    expect(
      await api.deleteWorkspace(WORKSPACE_ID),
    ).toBeUndefined();

    expect(fetchMock).toHaveBeenCalledWith(
      `/api/backend/workspaces/${WORKSPACE_ID}`,
      expect.objectContaining({
        method: "DELETE",
      }),
    );
  });

  it("uploads a multipart document", async () => {
    const file = new File(
      ["PostgreSQL database"],
      "database.txt",
      { type: "text/plain" },
    );

    fetchMock.mockResolvedValue(
      Response.json({
        document_id: DOCUMENT_ID,
        duplicate: false,
      }),
    );

    await api.uploadDocument(WORKSPACE_ID, file);

    const [url, options] = fetchMock.mock.calls[0];

    expect(url).toBe(
      `/api/backend/workspaces/${WORKSPACE_ID}/documents`,
    );

    expect(options?.body).toBeInstanceOf(FormData);

    const form = options?.body as FormData;

    expect(form.get("file")).toBeInstanceOf(File);

    expect(
      new Headers(options?.headers).has("content-type"),
    ).toBe(false);
  });

  it("retrieves document status", async () => {
    fetchMock.mockResolvedValue(
      Response.json({ status: "ready" }),
    );

    await api.getDocumentStatus(DOCUMENT_ID);

    expect(fetchMock).toHaveBeenCalledWith(
      `/api/backend/documents/${DOCUMENT_ID}/status`,
      expect.any(Object),
    );
  });

  it("retrieves conversation history", async () => {
    fetchMock.mockResolvedValue(
      Response.json({ messages: [] }),
    );

    await api.getConversation(CONVERSATION_ID);

    expect(fetchMock).toHaveBeenCalledWith(
      `/api/backend/conversations/${CONVERSATION_ID}`,
      expect.any(Object),
    );
  });

  it("uses hybrid search by default", async () => {
    fetchMock.mockResolvedValue(
      Response.json({ results: [] }),
    );

    await api.search(
      WORKSPACE_ID,
      "PostgreSQL",
    );

    const [, options] = fetchMock.mock.calls[0];

    expect(JSON.parse(String(options?.body))).toEqual({
      query: "PostgreSQL",
      mode: "hybrid",
      top_k: 5,
    });
  });

  it("forwards the chat abort signal", async () => {
    const controller = new AbortController();

    const response = new Response("data: test\n\n", {
      headers: {
        "Content-Type": "text/event-stream",
      },
    });

    fetchMock.mockResolvedValue(response);

    expect(
      await api.chat(
        WORKSPACE_ID,
        {
          question: "What is PostgreSQL?",
          conversation_id: null,
        },
        controller.signal,
      ),
    ).toBe(response);

    expect(fetchMock).toHaveBeenCalledWith(
      `/api/backend/workspaces/${WORKSPACE_ID}/chat`,
      expect.objectContaining({
        signal: controller.signal,
        method: "POST",
        headers: expect.objectContaining({
          Accept: "text/event-stream",
        }),
      }),
    );
  });

  it("propagates network errors", async () => {
    fetchMock.mockRejectedValue(
      new Error("Connection failed"),
    );

    await expect(
      api.listWorkspaces(),
    ).rejects.toThrow("Connection failed");
  });
});