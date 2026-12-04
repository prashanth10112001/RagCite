"use client";

import {
  useCallback,
  useEffect,
  useRef,
  useState,
} from "react";

import { useParams } from "next/navigation";
import Link from "next/link";

import {
  UploadCloud,
  FileText,
  Trash2,
  LoaderCircle,
  MessageSquare,
  RefreshCw,
} from "lucide-react";

import { toast } from "sonner";

import { api } from "@/lib/api";

import {
  errorMessage,
  formatBytes,
  formatDate,
} from "@/lib/utils";

import type {
  DocumentItem,
  DocumentStatus,
} from "@/types/api";

const STATUS_STYLES: Record<DocumentStatus, string> = {
  queued: "bg-slate-500/10 text-muted",
  processing: "bg-amber-500/10 text-amber-600 dark:text-amber-400",
  ready: "bg-green-500/10 text-green-600 dark:text-green-400",
  failed: "bg-red-500/10 text-red-600 dark:text-red-400",
};

export default function DocumentsPage() {
  const { workspaceId } =
    useParams<{ workspaceId: string }>();

  const fileInput = useRef<HTMLInputElement>(null);
  const uploadLock = useRef(false);

  const [documents, setDocuments] =
    useState<DocumentItem[]>([]);

  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState("");

  const loadDocuments = useCallback(async () => {
    try {
      const result =
        await api.listDocuments(workspaceId);

      setDocuments(result);
      setError("");
    } catch (error) {
      setError(errorMessage(error));
    } finally {
      setLoading(false);
    }
  }, [workspaceId]);

  useEffect(() => {
  let active = true;

  api.listDocuments(workspaceId)
    .then((result) => {
      if (active) {
        setDocuments(result);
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
}, [workspaceId]);

  const activeDocuments = documents.filter(
    (document) =>
      document.status === "queued" ||
      document.status === "processing",
  );

  const hasActiveDocuments =
    activeDocuments.length > 0;

  useEffect(() => {
    if (!hasActiveDocuments) return;

    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;

    async function poll() {
      await loadDocuments();

      if (!stopped) {
        timer = setTimeout(poll, 2500);
      }
    }

    timer = setTimeout(poll, 2500);

    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [hasActiveDocuments, loadDocuments]);

  async function upload(file?: File) {
    if (!file || uploadLock.current) {
      return;
    }

    const extension =
      file.name.split(".").pop()?.toLowerCase();

    if (
      !extension ||
      !["pdf", "docx", "txt", "md", "csv"].includes(
        extension,
      )
    ) {
      toast.error("Unsupported file format");
      return;
    }

    if (file.size > 10 * 1024 * 1024) {
      toast.error("Maximum file size is 10 MB");
      return;
    }

    uploadLock.current = true;
    setUploading(true);

    try {
      const result = await api.uploadDocument(
        workspaceId,
        file,
      );

      if (result.duplicate) {
        toast.info("Document already exists");
      } else {
        toast.success(
          "Document uploaded. Processing started.",
        );
      }

      await loadDocuments();
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      uploadLock.current = false;
      setUploading(false);

      if (fileInput.current) {
        fileInput.current.value = "";
      }
    }
  }

  async function deleteDocument(
    document: DocumentItem,
  ) {
    if (
      !window.confirm(
        `Delete ${document.filename}?`,
      )
    ) {
      return;
    }

    try {
      await api.deleteDocument(document.id);

      setDocuments((previous) =>
        previous.filter(
          (item) => item.id !== document.id,
        ),
      );

      toast.success("Document deleted");
    } catch (error) {
      toast.error(errorMessage(error));
    }
  }

  const readyCount = documents.filter(
    (document) => document.status === "ready",
  ).length;

  const totalChunks = documents.reduce(
    (total, document) =>
      total + document.chunk_count,
    0,
  );

  return (
    <div className="mx-auto w-full max-w-6xl px-5 py-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold">
            Documents
          </h1>

          <p className="mt-2 text-sm text-muted">
            Upload and manage your knowledge sources.
          </p>
        </div>

        {readyCount > 0 && (
          <Link
            href={`/workspaces/${workspaceId}/chat`}
            className="btn-primary"
          >
            <MessageSquare size={17} />
            Ask your documents
          </Link>
        )}
      </div>

      <div className="mt-6 grid grid-cols-2 gap-3 md:grid-cols-4">
        {[
          ["Documents", documents.length],
          ["Ready", readyCount],
          ["Processing", activeDocuments.length],
          ["Indexed chunks", totalChunks],
        ].map(([label, value]) => (
          <div
            key={label}
            className="panel p-5"
          >
            <p className="text-sm text-muted">{label}</p>

            <p className="mt-2 text-2xl font-semibold">
              {value}
            </p>
          </div>
        ))}
      </div>

      <div
        onDragOver={(event) => {
          event.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(event) => {
          event.preventDefault();
          setDragging(false);

          void upload(event.dataTransfer.files[0]);
        }}
        className={
          "mt-6 rounded-xl border-2 border-dashed p-10 text-center transition-colors " +
          (dragging
            ? "border-accent bg-accent/5"
            : "bg-surface")
        }
      >
        <input
          ref={fileInput}
          type="file"
          accept=".pdf,.docx,.txt,.md,.csv"
          className="hidden"
          onChange={(event) =>
            void upload(event.target.files?.[0])
          }
        />

        <UploadCloud
          size={36}
          className="mx-auto text-accent"
        />

        <h2 className="mt-4 font-semibold">
          Drag and drop your document
        </h2>

        <p className="mt-2 text-sm text-muted">
          PDF, DOCX, TXT, Markdown and CSV · Up to 10 MB
        </p>

        <button
          disabled={uploading}
          className="btn-primary mt-5"
          onClick={() => fileInput.current?.click()}
        >
          {uploading ? (
            <>
              <LoaderCircle
                size={17}
                className="animate-spin"
              />
              Uploading...
            </>
          ) : (
            "Browse files"
          )}
        </button>
      </div>

      {error && (
        <div className="error-box mt-5">{error}</div>
      )}

      <div className="panel mt-8 overflow-hidden">
        <div className="flex items-center justify-between border-b p-4">
          <h2 className="font-semibold">
            Uploaded documents
          </h2>

          <button
            className="icon-button"
            aria-label="Refresh documents"
            onClick={() => void loadDocuments()}
          >
            <RefreshCw size={17} />
          </button>
        </div>

        {loading ? (
          <div className="flex justify-center p-10">
            <LoaderCircle
              className="animate-spin text-muted"
            />
          </div>
        ) : documents.length === 0 ? (
          <p className="p-12 text-center text-sm text-muted">
            No documents uploaded yet.
          </p>
        ) : (
          <div className="divide-y">
            {documents.map((document) => (
              <div
                key={document.id}
                className="flex flex-wrap items-center gap-4 p-4"
              >
                <div className="rounded-lg bg-background p-3">
                  <FileText
                    size={22}
                    className="text-muted"
                  />
                </div>

                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium">
                    {document.filename}
                  </p>

                  <p className="mt-1 text-xs text-muted">
                    {formatBytes(document.file_size)}
                    {" · "}
                    {document.chunk_count} chunks
                    {" · "}
                    {formatDate(document.created_at)}
                  </p>

                  {document.error_reason && (
                    <p className="mt-2 text-xs text-red-500">
                      {document.error_reason}
                    </p>
                  )}
                </div>

                <span
                  className={
                    "flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium capitalize " +
                    STATUS_STYLES[document.status]
                  }
                >
                  {document.status === "processing" && (
                    <LoaderCircle
                      size={12}
                      className="animate-spin"
                    />
                  )}

                  {document.status}
                </span>

                <button
                  disabled={
                    document.status === "queued" ||
                    document.status === "processing"
                  }
                  className="icon-button hover:text-red-500"
                  aria-label={`Delete ${document.filename}`}
                  onClick={() =>
                    void deleteDocument(document)
                  }
                >
                  <Trash2 size={17} />
                </button>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}