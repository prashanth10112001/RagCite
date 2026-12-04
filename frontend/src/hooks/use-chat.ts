"use client";

import {
  useCallback,
  useEffect,
  useRef,
  useState,
} from "react";

import { api } from "@/lib/api";
import { parseSSE } from "@/lib/sse";
import { errorMessage } from "@/lib/utils";

import type {
  Conversation,
  Message,
} from "@/types/api";

function createMessage(
  role: "user" | "assistant",
  content: string,
  conversationId: string,
): Message {
  const now = new Date().toISOString();

  return {
    id: crypto.randomUUID(),
    conversation_id: conversationId,
    role,
    content,
    status:
      role === "assistant"
        ? "pending"
        : "completed",
    sources: [],
    provider: null,
    model: null,
    fallback_used: false,
    metrics: {},
    created_at: now,
    updated_at: now,
  };
}

export function useChat(workspaceId: string) {
  const [messages, setMessages] =
    useState<Message[]>([]);

  const [conversations, setConversations] =
    useState<Conversation[]>([]);

  const [conversationId, setConversationId] =
    useState<string | null>(null);

  const [streaming, setStreaming] = useState(false);
  const [loadingHistory, setLoadingHistory] =
    useState(false);

  const [error, setError] = useState("");

  const controllerRef =
    useRef<AbortController | null>(null);

  const historyLock = useRef(false);
  const mounted = useRef(true);

  const refreshConversations = useCallback(
    async () => {
      try {
        const result =
          await api.listConversations(workspaceId);

        if (mounted.current) {
          setConversations(result);
        }
      } catch (error) {
        if (mounted.current) {
          setError(errorMessage(error));
        }
      }
    },
    [workspaceId],
  );

  useEffect(() => {
  mounted.current = true;

  let active = true;

  api.listConversations(workspaceId)
    .then((result) => {
      if (active) {
        setConversations(result);
      }
    })
    .catch((error: unknown) => {
      if (active) {
        setError(errorMessage(error));
      }
    });

  return () => {
    active = false;
    mounted.current = false;
    controllerRef.current?.abort();
  };
}, [workspaceId]);

  async function loadConversation(id: string) {
    if (
      controllerRef.current ||
      historyLock.current
    ) {
      return;
    }

    historyLock.current = true;
    setLoadingHistory(true);
    setError("");

    try {
      const result =
        await api.getConversation(id);

      if (result.workspace_id !== workspaceId) {
        throw new Error(
          "Conversation belongs to another workspace",
        );
      }

      setConversationId(result.id);
      setMessages(result.messages);
    } catch (error) {
      setError(errorMessage(error));
    } finally {
      historyLock.current = false;
      setLoadingHistory(false);
    }
  }

  function newConversation() {
    if (
      controllerRef.current ||
      historyLock.current
    ) {
      return;
    }

    setConversationId(null);
    setMessages([]);
    setError("");
  }

  async function deleteConversation(id: string) {
    if (
      controllerRef.current ||
      historyLock.current
    ) {
      return;
    }

    try {
      await api.deleteConversation(id);

      setConversations((previous) =>
        previous.filter(
          (item) => item.id !== id,
        ),
      );

      if (conversationId === id) {
        newConversation();
      }
    } catch (error) {
      setError(errorMessage(error));
    }
  }

  async function sendQuestion(rawQuestion: string) {
    const question = rawQuestion.trim();

    if (
      !question ||
      question.length > 2000 ||
      controllerRef.current ||
      historyLock.current
    ) {
      return;
    }

    const controller = new AbortController();

    controllerRef.current = controller;

    setStreaming(true);
    setError("");

    const user = createMessage(
      "user",
      question,
      conversationId ?? "",
    );

    let assistant = createMessage(
      "assistant",
      "",
      conversationId ?? "",
    );

    let currentConversationId = conversationId;
    let completed = false;

    setMessages((previous) => [
      ...previous,
      user,
      assistant,
    ]);

    function updateAssistant(
      patch: Partial<Message>,
    ) {
      const previousId = assistant.id;

      assistant = {
        ...assistant,
        ...patch,
      };

      const updated = assistant;

      if (mounted.current) {
        setMessages((previous) =>
          previous.map((message) =>
            message.id === previousId
              ? updated
              : message,
          ),
        );
      }
    }

    try {
      const response = await api.chat(
        workspaceId,
        {
          question,
          conversation_id: conversationId,
        },
        controller.signal,
      );

      for await (const event of parseSSE(response)) {
        switch (event.type) {
          case "meta":
            currentConversationId =
              event.conversation_id;

            setConversationId(
              event.conversation_id,
            );

            setMessages((previous) =>
              previous.map((message) =>
                message.id === user.id
                  ? {
                      ...message,
                      id: event.user_message_id,
                      conversation_id:
                        event.conversation_id,
                    }
                  : message,
              ),
            );

            updateAssistant({
              id: event.assistant_message_id,
              conversation_id:
                event.conversation_id,
              status: event.status,
            });

            break;

          case "token":
            updateAssistant({
              content:
                assistant.content + event.text,
            });

            break;

          case "replace":
            updateAssistant({
              content: event.text,
            });

            break;

          case "sources":
            updateAssistant({
              sources: event.sources,
            });

            break;

          case "done":
            updateAssistant({
              id: event.message_id,
              status: event.status,
              provider: event.provider,
              model: event.model,
              fallback_used:
                event.fallback_used,
              metrics: event.metrics,
            });

            completed = true;

            break;

          case "error":
            throw new Error(event.message);
        }

        if (completed) break;
      }

      if (!completed) {
        throw new Error(
          "Stream ended before completion",
        );
      }
    } catch (error) {
      const cancelled = controller.signal.aborted;

      updateAssistant({
        status: cancelled
          ? "cancelled"
          : "failed",
        content: "",
        sources: [],
      });

      if (!cancelled && mounted.current) {
        setError(errorMessage(error));
      }

      // Reconcile with the database if the response
      // was persisted before the connection ended.
      if (currentConversationId && mounted.current) {
        try {
          const history = await api.getConversation(
            currentConversationId,
          );

          setMessages(history.messages);
        } catch {
          // Keep the local failure state.
        }
      }
    } finally {
      controllerRef.current = null;

      if (mounted.current) {
        setStreaming(false);
        void refreshConversations();
      }
    }
  }

  function stopGeneration() {
    controllerRef.current?.abort();
  }

  return {
    messages,
    conversations,
    conversationId,
    streaming,
    loadingHistory,
    error,
    sendQuestion,
    stopGeneration,
    newConversation,
    loadConversation,
    deleteConversation,
    refreshConversations,
  };
}