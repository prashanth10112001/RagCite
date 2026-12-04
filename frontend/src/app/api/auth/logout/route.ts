import { NextResponse } from "next/server";

import {
  apiError,
  isTrustedOrigin,
  SESSION_COOKIE,
  sessionCookieOptions,
} from "@/lib/server";

export async function POST(request: Request) {
  if (!isTrustedOrigin(request)) {
    return apiError("Untrusted request origin", 403);
  }

  const response = NextResponse.json({
    authenticated: false,
  });

  response.cookies.set(
    SESSION_COOKIE,
    "",
    {
      ...sessionCookieOptions(),
      maxAge: 0,
    },
  );

  return response;
}