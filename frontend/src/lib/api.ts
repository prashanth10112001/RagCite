import type {
  User,
  Workspace,
  DocumentItem,
  DocumentUploadResponse,
  Conversation,
  ConversationDetail,
  ChatRequest,
  SearchResponse,
} from "@/types/api";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    public requestId?: string,
    public retryAfter?: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export async function ensureSuccess(
  response: Response,
): Promise<Response> {
  if (response.ok) {
    return response;
  }

  let message = "Request failed";

  try {
    const body = await response.json();

    if (typeof body.detail === "string") {
      message = body.detail;
    } else if (Array.isArray(body.detail)) {
      message = body.detail
        .map(
          (item: { msg?: string }) =>
            item.msg ?? "Invalid input",
        )
        .join("; ");
    }
  } catch {
    message = `Request failed (${response.status})`;
  }

  if (
    response.status === 401 &&
    typeof window !== "undefined" &&
    !["/login", "/register"].includes(
      window.location.pathname,
    )
  ) {
    // Force a full navigation to discard protected client state.
window.location.replace("/login");
  }

  throw new ApiError(
    response.status,
    message,
    response.headers.get("x-request-id") ?? undefined,
    response.headers.get("retry-after") ?? undefined,
  );
}

async function request<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const headers = new Headers(options.headers);

  if (
    options.body &&
    !(options.body instanceof FormData)
  ) {
    headers.set(
      "Content-Type",
      "application/json",
    );
  }

  const response = await fetch(
    `/api/backend${path}`,
    {
      ...options,
      headers,
      cache: "no-store",
    },
  );

  await ensureSuccess(response);

  if (response.status === 204) {
    return undefined as T;
  }

  return response.json();
}

export const api = {
  async login(email: string, password: string) {
    const response = await fetch(
      "/api/auth/login",
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ email, password }),
      },
    );

    await ensureSuccess(response);
  },

  register(email: string, password: string) {
    return request<User>("/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
  },

  async logout() {
    const response = await fetch(
      "/api/auth/logout",
      { method: "POST" },
    );

    await ensureSuccess(response);
  },

  me() {
    return request<User>("/auth/me");
  },

  listWorkspaces() {
    return request<Workspace[]>("/workspaces");
  },

  getWorkspace(id: string) {
    return request<Workspace>(
      `/workspaces/${id}`,
    );
  },

  createWorkspace(name: string) {
    return request<Workspace>("/workspaces", {
      method: "POST",
      body: JSON.stringify({ name }),
    });
  },

  deleteWorkspace(id: string) {
    return request<void>(
      `/workspaces/${id}`,
      { method: "DELETE" },
    );
  },

  listDocuments(workspaceId: string) {
    return request<DocumentItem[]>(
      `/workspaces/${workspaceId}/documents`,
    );
  },

  getDocumentStatus(documentId: string) {
    return request<DocumentItem>(
      `/documents/${documentId}/status`,
    );
  },

  uploadDocument(
    workspaceId: string,
    file: File,
  ) {
    const form = new FormData();

    form.append("file", file);

    return request<DocumentUploadResponse>(
      `/workspaces/${workspaceId}/documents`,
      {
        method: "POST",
        body: form,
      },
    );
  },

  deleteDocument(documentId: string) {
    return request<void>(
      `/documents/${documentId}`,
      { method: "DELETE" },
    );
  },

  listConversations(workspaceId: string) {
    return request<Conversation[]>(
      `/workspaces/${workspaceId}/conversations`,
    );
  },

  getConversation(conversationId: string) {
    return request<ConversationDetail>(
      `/conversations/${conversationId}`,
    );
  },

  deleteConversation(conversationId: string) {
    return request<void>(
      `/conversations/${conversationId}`,
      { method: "DELETE" },
    );
  },

  search(
    workspaceId: string,
    query: string,
    mode: "semantic" | "keyword" | "hybrid" = "hybrid",
    topK = 5,
  ) {
    return request<SearchResponse>(
      `/workspaces/${workspaceId}/search`,
      {
        method: "POST",
        body: JSON.stringify({
          query,
          mode,
          top_k: topK,
        }),
      },
    );
  },

  async chat(
    workspaceId: string,
    data: ChatRequest,
    signal: AbortSignal,
  ) {
    const response = await fetch(
      `/api/backend/workspaces/${workspaceId}/chat`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Accept: "text/event-stream",
        },
        body: JSON.stringify(data),
        signal,
      },
    );

    return ensureSuccess(response);
  },
};