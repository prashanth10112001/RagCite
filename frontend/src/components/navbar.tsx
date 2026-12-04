"use client";

import { useRouter } from "next/navigation";
import { LogOut } from "lucide-react";
import { toast } from "sonner";

import Brand from "@/components/brand";
import ThemeToggle from "@/components/theme-toggle";

import { api } from "@/lib/api";
import { errorMessage } from "@/lib/utils";

export default function Navbar({
  email,
}: {
  email: string;
}) {
  const router = useRouter();

  async function logout() {
    try {
      await api.logout();

      router.replace("/login");
      router.refresh();
    } catch (error) {
      toast.error(errorMessage(error));
    }
  }

  return (
    <header className="flex h-16 shrink-0 items-center justify-between border-b bg-surface px-4 md:px-8">
      <Brand />

      <div className="flex items-center gap-3">
        <ThemeToggle />

        <span className="hidden max-w-56 truncate text-sm text-muted sm:block">
          {email}
        </span>

        <div className="flex h-8 w-8 items-center justify-center rounded-full bg-accent/15 text-sm font-semibold text-accent">
          {email.charAt(0).toUpperCase()}
        </div>

        <button
          onClick={logout}
          className="icon-button"
          aria-label="Sign out"
        >
          <LogOut size={18} />
        </button>
      </div>
    </header>
  );
}