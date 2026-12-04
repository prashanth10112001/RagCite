import { NextResponse } from "next/server";

import {
  apiError,
  backendUrl,
  isTrustedOrigin,
  SESSION_COOKIE,
  sessionCookieOptions,
} from "@/lib/server";

export async function POST(request: Request) {
  if (!isTrustedOrigin(request)) {
    return apiError("Untrusted request origin", 403);
  }

  try {
    const { email, password } = await request.json();

    if (
      typeof email !== "string" ||
      typeof password !== "string"
    ) {
      return apiError("Invalid credentials", 400);
    }

    const form = new URLSearchParams();

    form.set("username", email);
    form.set("password", password);

    const upstream = await fetch(
      backendUrl("/api/auth/login"),
      {
        method: "POST",
        headers: {
          "Content-Type":
            "application/x-www-form-urlencoded",
        },
        body: form,
        cache: "no-store",
        signal: AbortSignal.timeout(30000),
      },
    );

    const data = await upstream.json();

    if (!upstream.ok) {
      const response = NextResponse.json(data, {
        status: upstream.status,
      });

      const retryAfter =
        upstream.headers.get("retry-after");

      if (retryAfter) {
        response.headers.set(
          "Retry-After",
          retryAfter,
        );
      }

      return response;
    }

    if (typeof data.access_token !== "string") {
      return apiError("Invalid authentication response", 502);
    }

    const response = NextResponse.json({
      authenticated: true,
    });

    response.cookies.set(
      SESSION_COOKIE,
      data.access_token,
      sessionCookieOptions(),
    );

    response.headers.set("Cache-Control", "no-store");

    return response;
  } catch {
    return apiError(
      "Authentication service unavailable",
      503,
    );
  }
}