import { redirect } from "next/navigation";

import { getSessionToken } from "@/lib/server";

export default async function HomePage() {
  const token = await getSessionToken();

  redirect(token ? "/workspaces" : "/login");
}