import "server-only";

import { cookies } from "next/headers";
import { NextResponse } from "next/server";

export const SESSION_COOKIE = "ragcite_session";

export function backendUrl(path: string): string {
  const base = process.env.BACKEND_URL;

  if (!base) {
    throw new Error("BACKEND_URL is not configured");
  }

  return `${base.replace(/\/+$/, "")}${path}`;
}

export async function getSessionToken() {
  const store = await cookies();

  return store.get(SESSION_COOKIE)?.value;
}

export function sessionCookieOptions() {
  return {
    httpOnly: true,
    secure: process.env.SESSION_COOKIE_SECURE === "true",
    sameSite: "strict" as const,
    path: "/",
    maxAge: Number(
      process.env.SESSION_MAX_AGE_SECONDS ?? 3600,
    ),
  };
}

export function isTrustedOrigin(request: Request): boolean {
  const origin = request.headers.get("origin");
  const configuredOrigin = process.env.APP_ORIGIN;

  if (!origin || !configuredOrigin) {
    return false;
  }

  return origin === configuredOrigin;
}

export function apiError(
  detail: string,
  status: number,
) {
  return NextResponse.json(
    { detail },
    { status },
  );
}