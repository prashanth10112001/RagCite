"use client";

import { useEffect, useState } from "react";

import Link from "next/link";
import { usePathname } from "next/navigation";

import {
  ArrowLeft,
  Files,
  MessagesSquare,
} from "lucide-react";

import { api } from "@/lib/api";

export default function WorkspaceNav({
  workspaceId,
}: {
  workspaceId: string;
}) {
  const pathname = usePathname();

  const [name, setName] = useState("Workspace");

  useEffect(() => {
    let active = true;

    api.getWorkspace(workspaceId)
      .then((workspace) => {
        if (active) setName(workspace.name);
      })
      .catch(() => {
        if (active) setName("Workspace unavailable");
      });

    return () => {
      active = false;
    };
  }, [workspaceId]);

  const tabs = [
    {
      label: "Documents",
      href: `/workspaces/${workspaceId}/documents`,
      icon: Files,
    },
    {
      label: "Chat",
      href: `/workspaces/${workspaceId}/chat`,
      icon: MessagesSquare,
    },
  ];

  return (
    <div className="border-b bg-surface px-5 py-3">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-4">
        <Link
          href="/workspaces"
          className="icon-button"
          aria-label="All workspaces"
        >
          <ArrowLeft size={18} />
        </Link>

        <h1 className="max-w-64 truncate text-sm font-semibold">
          {name}
        </h1>

        <div className="flex gap-2">
          {tabs.map((tab) => {
            const Icon = tab.icon;

            return (
              <Link
                key={tab.href}
                href={tab.href}
                className={
                  "flex items-center gap-2 rounded-lg px-3 py-2 text-sm " +
                  (pathname === tab.href
                    ? "bg-accent/10 font-medium text-accent"
                    : "text-muted hover:bg-background")
                }
              >
                <Icon size={16} />
                {tab.label}
              </Link>
            );
          })}
        </div>
      </div>
    </div>
  );
}