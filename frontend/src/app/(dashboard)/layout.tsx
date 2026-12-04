import { redirect } from "next/navigation";

import Navbar from "@/components/navbar";

import {
  backendUrl,
  getSessionToken,
} from "@/lib/server";

import type { User } from "@/types/api";

export default async function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const token = await getSessionToken();

  if (!token) {
    redirect("/login");
  }

  let response: Response;

  try {
    response = await fetch(
      backendUrl("/api/auth/me"),
      {
        headers: {
          Authorization: `Bearer ${token}`,
        },
        cache: "no-store",
        signal: AbortSignal.timeout(10000),
      },
    );
  } catch {
    return (
      <main className="flex min-h-screen items-center justify-center p-6">
        <div className="panel max-w-md p-8 text-center">
          <h1 className="text-xl font-semibold">
            Backend unavailable
          </h1>

          <p className="mt-3 text-sm text-muted">
            Check that the RagCite backend is running,
            then reload this page.
          </p>
        </div>
      </main>
    );
  }

  if (response.status === 401) {
    redirect("/login");
  }

  if (!response.ok) {
    throw new Error("Unable to verify session");
  }

  const user: User = await response.json();

  return (
    <div className="flex min-h-screen flex-col">
      <Navbar email={user.email} />

      <main className="flex flex-1 flex-col">
        {children}
      </main>
    </div>
  );
}