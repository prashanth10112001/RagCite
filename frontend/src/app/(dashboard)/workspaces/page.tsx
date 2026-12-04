"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";

import {
  FolderOpen,
  Plus,
  ArrowUpRight,
  Trash2,
  LoaderCircle,
  Database,
} from "lucide-react";

import { toast } from "sonner";

import { api } from "@/lib/api";
import { errorMessage, formatDate } from "@/lib/utils";

import type { Workspace } from "@/types/api";

export default function WorkspacesPage() {
  const [workspaces, setWorkspaces] =
    useState<Workspace[]>([]);

  const [name, setName] = useState("");
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
  const [showForm, setShowForm] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      setError("");
      setWorkspaces(await api.listWorkspaces());
    } catch (error) {
      setError(errorMessage(error));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
  let active = true;

  api.listWorkspaces()
    .then((result) => {
      if (active) {
        setWorkspaces(result);
        setError("");
      }
    })
    .catch((error: unknown) => {
      if (active) {
        setError(errorMessage(error));
      }
    })
    .finally(() => {
      if (active) {
        setLoading(false);
      }
    });

  return () => {
    active = false;
  };
}, []);

  async function createWorkspace(
    event: React.FormEvent,
  ) {
    event.preventDefault();

    if (!name.trim() || creating) {
      return;
    }

    setCreating(true);

    try {
      const workspace =
        await api.createWorkspace(name.trim());

      setWorkspaces((previous) => [
        workspace,
        ...previous,
      ]);

      setName("");
      setShowForm(false);

      toast.success("Workspace created");
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setCreating(false);
    }
  }

  async function deleteWorkspace(
    workspace: Workspace,
  ) {
    const confirmed = window.confirm(
      `Delete "${workspace.name}" and all its documents and conversations?`,
    );

    if (!confirmed) return;

    try {
      await api.deleteWorkspace(workspace.id);

      setWorkspaces((previous) =>
        previous.filter(
          (item) => item.id !== workspace.id,
        ),
      );

      toast.success("Workspace deleted");
    } catch (error) {
      toast.error(errorMessage(error));
    }
  }

  return (
    <div className="mx-auto w-full max-w-6xl px-5 py-10">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-sm font-medium text-accent">
            KNOWLEDGE BASE
          </p>

          <h1 className="mt-2 text-3xl font-semibold tracking-tight">
            Your workspaces
          </h1>

          <p className="mt-2 text-sm text-muted">
            Organize your documents into independent
            knowledge collections.
          </p>
        </div>

        <button
          className="btn-primary"
          onClick={() => setShowForm(!showForm)}
        >
          <Plus size={17} />
          New workspace
        </button>
      </div>

      <div className="panel mt-8 flex items-center gap-4 p-5">
        <div className="rounded-xl bg-accent/10 p-3 text-accent">
          <Database size={23} />
        </div>

        <div>
          <p className="text-sm text-muted">
            Total workspaces
          </p>
          <p className="text-2xl font-semibold">
            {workspaces.length}
          </p>
        </div>
      </div>

      {showForm && (
        <form
          onSubmit={createWorkspace}
          className="panel mt-6 space-y-4 p-5"
        >
          <label
            htmlFor="workspace-name"
            className="text-sm font-medium"
          >
            Workspace name
          </label>

          <input
            id="workspace-name"
            className="input"
            value={name}
            maxLength={100}
            required
            placeholder="e.g. Backend engineering"
            onChange={(event) =>
              setName(event.target.value)
            }
          />

          <div className="flex gap-3">
            <button
              disabled={creating || !name.trim()}
              className="btn-primary"
            >
              {creating ? "Creating..." : "Create"}
            </button>

            <button
              type="button"
              className="btn-secondary"
              onClick={() => setShowForm(false)}
            >
              Cancel
            </button>
          </div>
        </form>
      )}

      {error && (
        <div className="error-box mt-6">
          {error}
          <button
            className="ml-3 underline"
            onClick={() => void load()}
          >
            Retry
          </button>
        </div>
      )}

      {loading ? (
        <div className="flex justify-center py-24">
          <LoaderCircle
            className="animate-spin text-muted"
            size={28}
          />
        </div>
      ) : (
        <div className="mt-8 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {workspaces.map((workspace) => (
            <article
              key={workspace.id}
              className="panel p-5 transition-shadow hover:shadow-md"
            >
              <div className="flex items-center justify-between">
                <div className="rounded-xl bg-accent/10 p-3 text-accent">
                  <FolderOpen size={24} />
                </div>

                <button
                  className="icon-button hover:text-red-500"
                  aria-label={`Delete ${workspace.name}`}
                  onClick={() =>
                    void deleteWorkspace(workspace)
                  }
                >
                  <Trash2 size={17} />
                </button>
              </div>

              <h2 className="mt-5 truncate text-lg font-semibold">
                {workspace.name}
              </h2>

              <p className="mt-2 text-xs text-muted">
                Created {formatDate(workspace.created_at)}
              </p>

              <Link
                href={`/workspaces/${workspace.id}/documents`}
                className="btn-secondary mt-5 w-full"
              >
                Open workspace
                <ArrowUpRight size={16} />
              </Link>
            </article>
          ))}

          {workspaces.length === 0 && !error && (
            <div className="panel col-span-full py-16 text-center">
              <FolderOpen
                size={40}
                className="mx-auto text-muted"
              />

              <h2 className="mt-4 text-lg font-semibold">
                No workspaces yet
              </h2>

              <p className="mt-2 text-sm text-muted">
                Create your first workspace to begin.
              </p>

              <button
                className="btn-primary mt-5"
                onClick={() => setShowForm(true)}
              >
                Create workspace
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}