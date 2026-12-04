"use client";

import { Moon, Sun } from "lucide-react";
import { useTheme } from "next-themes";

export default function ThemeToggle() {
  const { resolvedTheme, setTheme } = useTheme();

  return (
    <button
      type="button"
      className="icon-button"
      aria-label="Toggle color theme"
      onClick={() =>
        setTheme(
          resolvedTheme === "dark"
            ? "light"
            : "dark",
        )
      }
    >
      <Sun
        size={18}
        className="hidden dark:block"
      />
      <Moon
        size={18}
        className="dark:hidden"
      />
    </button>
  );
}