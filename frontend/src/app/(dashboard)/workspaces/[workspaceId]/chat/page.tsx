"use client";

import {
  useEffect,
  useRef,
  useState,
} from "react";

import { useParams } from "next/navigation";
import Link from "next/link";

import {
  ArrowUp,
  BookOpenText,
  Copy,
  FileText,
  LoaderCircle,
  MessageSquare,
  Plus,
  Square,
  Trash2,
  PanelRightClose,
  PanelRightOpen,
} from "lucide-react";

import { toast } from "sonner";

import { api } from "@/lib/api";
import { useChat } from "@/hooks/use-chat";

import MarkdownAnswer from "@/components/markdown-answer";
import CitationViewer from "@/components/citation-viewer";

import {
  sourceLocation,
  errorMessage,
} from "@/lib/utils";

import type { Citation } from "@/types/api";

const SUGGESTIONS = [
  "Summarize the main topics in my documents.",
  "What are the key concepts I should know?",
  "Explain the most important technical details.",
];

export default function ChatPage() {
  const { workspaceId } =
    useParams<{ workspaceId: string }>();

  const chat = useChat(workspaceId);

  const [question, setQuestion] = useState("");

  const [source, setSource] =
    useState<Citation | null>(null);

  const [showSources, setShowSources] =
    useState(true);

  const [readyDocuments, setReadyDocuments] =
    useState<number | null>(null);

  const [documentError, setDocumentError] =
    useState("");

  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let active = true;

    api.listDocuments(workspaceId)
      .then((documents) => {
        if (active) {
          setReadyDocuments(
            documents.filter(
              (document) =>
                document.status === "ready",
            ).length,
          );
        }
      })
      .catch((error) => {
        if (active) {
          setDocumentError(errorMessage(error));
        }
      });

    return () => {
      active = false;
    };
  }, [workspaceId]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({
      block: "end",
    });
  }, [chat.messages]);

  function selectCitation(citation: Citation) {
    setSource(citation);
    setShowSources(true);
  }

  function send(value = question) {
    if (
      !value.trim() ||
      chat.streaming ||
      chat.loadingHistory ||
      !readyDocuments
    ) {
      return;
    }

    setQuestion("");
    setSource(null);

    void chat.sendQuestion(value);
  }

  return (
    <div className="grid min-h-[calc(100dvh-128px)] lg:h-[calc(100dvh-128px)] lg:grid-cols-[240px_minmax(0,1fr)] xl:grid-cols-[250px_minmax(0,1fr)_320px]">
      <aside className="border-b bg-surface p-4 lg:overflow-y-auto lg:border-b-0 lg:border-r">
        <button
          className="btn-primary w-full"
          disabled={
            chat.streaming || chat.loadingHistory
          }
          onClick={() => {
            chat.newConversation();
            setSource(null);
          }}
        >
          <Plus size={17} />
          New conversation
        </button>

        <p className="mb-3 mt-7 text-xs font-semibold tracking-wide text-muted">
          CONVERSATIONS
        </p>

        <div className="max-h-48 space-y-1 overflow-y-auto lg:max-h-none">
          {chat.conversations.map((conversation) => (
            <div
              key={conversation.id}
              className={
                "flex items-center gap-1 rounded-lg " +
                (chat.conversationId === conversation.id
                  ? "bg-accent/10 text-accent"
                  : "hover:bg-background")
              }
            >
              <button
                disabled={
                  chat.streaming ||
                  chat.loadingHistory
                }
                className="flex min-w-0 flex-1 items-center gap-2 p-2 text-left text-sm"
                onClick={() => {
                  setSource(null);

                  void chat.loadConversation(
                    conversation.id,
                  );
                }}
              >
                <MessageSquare
                  size={15}
                  className="shrink-0"
                />

                <span className="truncate">
                  {conversation.title}
                </span>
              </button>

              <button
                className="icon-button shrink-0 hover:text-red-500"
                disabled={
                  chat.streaming ||
                  chat.loadingHistory
                }
                aria-label="Delete conversation"
                onClick={() => {
                  if (
                    window.confirm(
                      "Delete this conversation?",
                    )
                  ) {
                    void chat.deleteConversation(
                      conversation.id,
                    );
                  }
                }}
              >
                <Trash2 size={14} />
              </button>
            </div>
          ))}

          {chat.conversations.length === 0 && (
            <p className="p-2 text-xs text-muted">
              No conversations yet.
            </p>
          )}
        </div>

        <Link
          href={`/workspaces/${workspaceId}/documents`}
          className="mt-6 flex items-center gap-2 rounded-lg p-2 text-sm text-muted hover:bg-background"
        >
          <FileText size={16} />
          Manage documents
        </Link>
      </aside>

      <section className="flex min-h-0 min-w-0 flex-col">
        <header className="flex shrink-0 items-center justify-between border-b bg-surface px-5 py-3">
          <div>
            <p className="text-sm font-semibold">
              Knowledge assistant
            </p>

            <p className="mt-1 text-xs text-muted">
              {readyDocuments === null
                ? "Checking documents..."
                : `${readyDocuments} ready documents`}
            </p>
          </div>

          <button
            className="icon-button"
            aria-label="Toggle source viewer"
            onClick={() => setShowSources(!showSources)}
          >
            {showSources
              ? <PanelRightClose size={19} />
              : <PanelRightOpen size={19} />}
          </button>
        </header>

        <div className="min-h-[400px] flex-1 overflow-y-auto px-4 py-6 md:px-8">
          <div className="mx-auto max-w-3xl">
            {chat.loadingHistory ? (
              <div className="flex justify-center py-20">
                <LoaderCircle
                  className="animate-spin text-muted"
                />
              </div>
            ) : chat.messages.length === 0 ? (
              <div className="py-16 text-center">
                <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-2xl bg-accent/10 text-accent">
                  <BookOpenText size={32} />
                </div>

                <h2 className="mt-6 text-2xl font-semibold tracking-tight">
                  Ask your knowledge base
                </h2>

                <p className="mx-auto mt-3 max-w-md text-sm leading-relaxed text-muted">
                  Get answers grounded in your uploaded
                  documents, with supporting citations.
                </p>

                {readyDocuments === 0 ? (
                  <Link
                    href={`/workspaces/${workspaceId}/documents`}
                    className="btn-primary mt-6"
                  >
                    Upload documents
                  </Link>
                ) : (
                  <div className="mx-auto mt-8 max-w-lg space-y-3">
                    {SUGGESTIONS.map((suggestion) => (
                      <button
                        key={suggestion}
                        disabled={!readyDocuments}
                        className="panel w-full p-4 text-left text-sm hover:border-accent"
                        onClick={() => send(suggestion)}
                      >
                        {suggestion}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            ) : (
              <div className="space-y-8">
                {chat.messages.map((message) =>
                  message.role === "user" ? (
                    <div
                      key={message.id}
                      className="flex justify-end"
                    >
                      <div className="max-w-[85%] whitespace-pre-wrap break-words rounded-2xl bg-accent/10 px-5 py-3 text-sm leading-relaxed">
                        {message.content}
                      </div>
                    </div>
                  ) : (
                    <article
                      key={message.id}
                      className="flex min-w-0 gap-3"
                    >
                      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-accent text-white">
                        <BookOpenText size={17} />
                      </div>

                      <div className="min-w-0 flex-1">
                        <h3 className="mb-2 text-sm font-semibold">
                          RagCite
                        </h3>

                        {message.status === "pending" &&
                          !message.content && (
                            <p className="flex items-center gap-2 text-sm text-muted">
                              <LoaderCircle
                                size={16}
                                className="animate-spin"
                              />
                              Retrieving and generating...
                            </p>
                          )}

                        {message.status === "failed" && (
                          <div className="error-box">
                            Answer generation failed.
                            Please try again.
                          </div>
                        )}

                        {message.status === "cancelled" && (
                          <p className="text-sm text-muted">
                            Generation stopped.
                          </p>
                        )}

                        {["pending", "completed"].includes(
                          message.status,
                        ) && (
                          <MarkdownAnswer
                            content={message.content}
                            sources={message.sources}
                            onCitation={selectCitation}
                          />
                        )}

                        {message.status === "pending" &&
                          message.content && (
                            <p className="mt-2 text-xs text-muted">
                              Generating · Sources not yet validated
                            </p>
                          )}

                        {message.status === "completed" && (
                          <>
                            {message.sources.length > 0 && (
                              <div className="mt-4 flex flex-wrap gap-2">
                                {message.sources.map((citation) => (
                                  <button
                                    key={citation.index}
                                    className="panel flex max-w-full items-center gap-2 px-3 py-2 text-left text-xs hover:border-accent"
                                    onClick={() =>
                                      selectCitation(citation)
                                    }
                                  >
                                    <FileText
                                      size={14}
                                      className="shrink-0 text-accent"
                                    />

                                    <div className="min-w-0">
                                      <p className="truncate font-medium">
                                        [{citation.index}]{" "}
                                        {citation.filename}
                                      </p>

                                      <p className="mt-1 text-muted">
                                        {sourceLocation(
                                          citation.source_metadata,
                                        )}
                                      </p>
                                    </div>
                                  </button>
                                ))}
                              </div>
                            )}

                            <div className="mt-4 flex flex-wrap items-center gap-3 text-xs text-muted">
                              {message.provider && (
                                <span className="capitalize">
                                  {message.provider}
                                </span>
                              )}

                              {message.fallback_used && (
                                <span>Fallback used</span>
                              )}

                              <span>
                                {message.sources.length} sources
                              </span>

                              {typeof message.metrics.total_ms ===
                                "number" && (
                                <span>
                                  {(message.metrics.total_ms / 1000)
                                    .toFixed(2)}s
                                </span>
                              )}

                              {message.metrics.citation_valid ===
                                false && (
                                <span className="text-amber-600">
                                  Citation correction applied
                                </span>
                              )}

                              <button
                                className="icon-button"
                                aria-label="Copy answer"
                                onClick={async () => {
                                  try {
                                    await navigator.clipboard.writeText(
                                      message.content,
                                    );

                                    toast.success("Answer copied");
                                  } catch {
                                    toast.error("Unable to copy");
                                  }
                                }}
                              >
                                <Copy size={14} />
                              </button>
                            </div>
                          </>
                        )}
                      </div>
                    </article>
                  ),
                )}
              </div>
            )}

            {chat.error && (
              <div
                role="alert"
                className="error-box mt-5"
              >
                {chat.error}
              </div>
            )}

            {documentError && (
              <div className="error-box mt-5">
                {documentError}
              </div>
            )}

            <div ref={bottomRef} />
          </div>
        </div>

        <div className="shrink-0 border-t bg-surface p-4">
          <form
            className="mx-auto max-w-3xl"
            onSubmit={(event) => {
              event.preventDefault();
              send();
            }}
          >
            <div className="panel flex items-end gap-2 p-2">
              <textarea
                className="min-h-16 max-h-36 flex-1 resize-none bg-transparent p-3 text-sm outline-none placeholder:text-muted"
                placeholder="Ask your documents..."
                maxLength={2000}
                value={question}
                disabled={
                  !readyDocuments ||
                  chat.loadingHistory
                }
                onChange={(event) =>
                  setQuestion(event.target.value)
                }
                onKeyDown={(event) => {
                  if (
                    event.key === "Enter" &&
                    !event.shiftKey &&
                    !event.nativeEvent.isComposing
                  ) {
                    event.preventDefault();
                    send();
                  }
                }}
              />

              {chat.streaming ? (
                <button
                  type="button"
                  onClick={chat.stopGeneration}
                  className="btn-secondary"
                  aria-label="Stop generation"
                >
                  <Square size={17} />
                </button>
              ) : (
                <button
                  disabled={
                    !question.trim() ||
                    !readyDocuments ||
                    chat.loadingHistory
                  }
                  className="btn-primary"
                  aria-label="Send question"
                >
                  <ArrowUp size={18} />
                </button>
              )}
            </div>

            <div className="mt-2 flex justify-between gap-3 text-xs text-muted">
              <span>
                AI-generated answers may contain mistakes.
                Verify the citations.
              </span>

              <span className="shrink-0">
                {question.length}/2000
              </span>
            </div>
          </form>
        </div>
      </section>

      {showSources && (
        <aside
          className={
            "border-l bg-surface xl:block " +
            (source
              ? "fixed inset-y-0 right-0 z-40 w-full max-w-sm shadow-xl xl:static xl:w-auto xl:shadow-none"
              : "hidden")
          }
        >
          <CitationViewer
            source={source}
            onClose={() => {
              setSource(null);
              setShowSources(false);
            }}
          />
        </aside>
      )}
    </div>
  );
}