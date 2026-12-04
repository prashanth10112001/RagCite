import { NextResponse } from "next/server";

import {
  apiError,
  backendUrl,
  getSessionToken,
  isTrustedOrigin,
  SESSION_COOKIE,
  sessionCookieOptions,
} from "@/lib/server";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

type RouteContext = {
  params: Promise<{ path: string[] }>;
};

const UUID_PATTERN =
  "[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-" +
  "[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-" +
  "[0-9a-fA-F]{12}";

const allowedRoutes: Record<string, RegExp[]> = {
  GET: [
    /^auth\/me$/,
    /^workspaces$/,
    new RegExp(`^workspaces/${UUID_PATTERN}$`),
    new RegExp(
      `^workspaces/${UUID_PATTERN}/documents$`,
    ),
    new RegExp(
      `^documents/${UUID_PATTERN}/status$`,
    ),
    new RegExp(
      `^workspaces/${UUID_PATTERN}/conversations$`,
    ),
    new RegExp(`^conversations/${UUID_PATTERN}$`),
  ],

  POST: [
    /^auth\/register$/,
    /^workspaces$/,
    new RegExp(
      `^workspaces/${UUID_PATTERN}/documents$`,
    ),
    new RegExp(
      `^workspaces/${UUID_PATTERN}/search$`,
    ),
    new RegExp(
      `^workspaces/${UUID_PATTERN}/chat$`,
    ),
  ],

  DELETE: [
    new RegExp(`^workspaces/${UUID_PATTERN}$`),
    new RegExp(`^documents/${UUID_PATTERN}$`),
    new RegExp(`^conversations/${UUID_PATTERN}$`),
  ],
};

async function proxy(
  request: Request,
  context: RouteContext,
) {
  const { path } = await context.params;
  const endpoint = path.join("/");
  const method = request.method;

  const allowed = allowedRoutes[method]?.some(
    (pattern) => pattern.test(endpoint),
  );

  if (!allowed) {
    return apiError("Endpoint not found", 404);
  }

  if (
    method !== "GET" &&
    !isTrustedOrigin(request)
  ) {
    return apiError("Untrusted request origin", 403);
  }

  const registration =
    method === "POST" &&
    endpoint === "auth/register";

  const token = await getSessionToken();

  if (!registration && !token) {
    return apiError("Authentication required", 401);
  }

  const headers = new Headers();

  if (!registration && token) {
    headers.set(
      "Authorization",
      `Bearer ${token}`,
    );
  }

  const contentType =
    request.headers.get("content-type");

  if (contentType) {
    headers.set("Content-Type", contentType);
  }

  const isChat = endpoint.endsWith("/chat");

  headers.set(
    "Accept",
    isChat
      ? "text/event-stream"
      : "application/json",
  );

  try {
    let body: ArrayBuffer | undefined;

    if (method === "POST") {
      const isUpload =
        endpoint.endsWith("/documents");

      const maxBytes = isUpload
        ? 11 * 1024 * 1024
        : 64 * 1024;

      const declaredLength = Number(
        request.headers.get("content-length") ?? 0,
      );

      if (declaredLength > maxBytes) {
        return apiError("Request is too large", 413);
      }

      body = await request.arrayBuffer();

      if (body.byteLength > maxBytes) {
        return apiError("Request is too large", 413);
      }
    }

    const upstream = await fetch(
      backendUrl(`/api/${endpoint}`),
      {
        method,
        headers,
        body,
        cache: "no-store",
        redirect: "manual",
        signal: AbortSignal.any([
          request.signal,
          AbortSignal.timeout(
            isChat ? 240000 : 30000,
          ),
        ]),
      },
    );

    const responseHeaders = new Headers({
      "Cache-Control": "no-store, no-transform",
    });

    for (const name of [
      "content-type",
      "retry-after",
      "x-request-id",
      "www-authenticate",
    ]) {
      const value = upstream.headers.get(name);

      if (value) {
        responseHeaders.set(name, value);
      }
    }

    if (isChat) {
      responseHeaders.set(
        "X-Accel-Buffering",
        "no",
      );
    }

    const response = new NextResponse(
      upstream.status === 204
        ? null
        : upstream.body,
      {
        status: upstream.status,
        headers: responseHeaders,
      },
    );

    if (upstream.status === 401 && !registration) {
      response.cookies.set(
        SESSION_COOKIE,
        "",
        {
          ...sessionCookieOptions(),
          maxAge: 0,
        },
      );
    }

    return response;
  } catch {
    return apiError(
      "Backend service unavailable",
      503,
    );
  }
}

export const GET = proxy;
export const POST = proxy;
export const DELETE = proxy;
