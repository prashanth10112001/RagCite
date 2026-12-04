"use client";

import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

import type { Citation } from "@/types/api";

export default function MarkdownAnswer({
  content,
  sources,
  onCitation,
}: {
  content: string;
  sources: Citation[];
  onCitation: (source: Citation) => void;
}) {
  const sourceMap = new Map(
    sources.map((source) => [
      source.index,
      source,
    ]),
  );

  const prepared = content.replace(
    /\[(\d{1,6})\](?!\()/g,
    (original, value: string) => {
      const index = Number(value);

      return sourceMap.has(index)
        ? `[${index}](#ragcite-source-${index})`
        : original;
    },
  );

  return (
    <div className="markdown-answer">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        skipHtml
        components={{
          img: () => null,

          a: ({ href, children }) => {
            const match =
              /^#ragcite-source-(\d+)$/.exec(
                href ?? "",
              );

            const source = match
              ? sourceMap.get(Number(match[1]))
              : undefined;

            if (!source) {
              return <span>{children}</span>;
            }

            return (
              <button
                type="button"
                className="mx-0.5 inline-flex rounded-md bg-accent/10 px-1.5 py-0.5 text-xs font-semibold text-accent hover:bg-accent/20"
                onClick={() => onCitation(source)}
                aria-label={`View source ${source.index}`}
              >
                {source.index}
              </button>
            );
          },
        }}
      >
        {prepared}
      </ReactMarkdown>
    </div>
  );
}