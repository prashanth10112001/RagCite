"use client";

import {
  FileText,
  X,
  Copy,
} from "lucide-react";

import { toast } from "sonner";

import type { Citation } from "@/types/api";
import { sourceLocation } from "@/lib/utils";

export default function CitationViewer({
  source,
  onClose,
}: {
  source: Citation | null;
  onClose: () => void;
}) {
  if (!source) {
    return (
      <div className="flex h-full flex-col items-center justify-center p-8 text-center">
        <FileText
          size={34}
          className="text-muted"
        />

        <p className="mt-4 text-sm font-medium">
          Source viewer
        </p>

        <p className="mt-2 text-xs leading-relaxed text-muted">
          Select a citation in an answer to inspect
          the supporting document excerpt.
        </p>
      </div>
    );
  }

  return (
    <section className="h-full overflow-y-auto p-5">
      <div className="flex items-center justify-between">
        <h2 className="font-semibold">
          Source {source.index}
        </h2>

        <button
          className="icon-button"
          onClick={onClose}
          aria-label="Close source viewer"
        >
          <X size={18} />
        </button>
      </div>

      <div className="panel mt-4 p-4">
        <div className="flex items-start gap-3">
          <FileText
            size={21}
            className="shrink-0 text-accent"
          />

          <div className="min-w-0">
            <h3 className="break-all text-sm font-semibold">
              {source.filename}
            </h3>

            <p className="mt-1 text-xs text-muted">
              {sourceLocation(
                source.source_metadata,
              )}
            </p>
          </div>
        </div>

        <div className="mt-4 border-t pt-4">
          <p className="text-xs text-muted">
            Semantic similarity
          </p>

          <p className="mt-1 text-lg font-semibold">
            {source.vector_score == null
              ? "Not available"
              : source.vector_score.toFixed(4)}
          </p>
        </div>

        <div className="mt-4 border-t pt-4">
          <div className="flex items-center justify-between">
            <p className="text-xs font-medium text-muted">
              RETRIEVED EXCERPT
            </p>

            <button
              className="icon-button"
              aria-label="Copy source excerpt"
              onClick={async () => {
                try {
                  await navigator.clipboard.writeText(
                    source.content,
                  );

                  toast.success("Excerpt copied");
                } catch {
                  toast.error("Unable to copy");
                }
              }}
            >
              <Copy size={15} />
            </button>
          </div>

          <p className="mt-3 whitespace-pre-wrap break-words text-sm leading-relaxed">
            {source.content}
          </p>
        </div>
      </div>

      <p className="mt-4 text-xs leading-relaxed text-muted">
        This is the retrieved source excerpt,
        not the original full document.
      </p>
    </section>
  );
}