import type {
  Citation,
  ChatEvent,
  Conversation,
  Message,
} from "@/types/api";

export const WORKSPACE_ID =
  "11111111-1111-4111-8111-111111111111";

export const CONVERSATION_ID =
  "22222222-2222-4222-8222-222222222222";

export const USER_MESSAGE_ID =
  "33333333-3333-4333-8333-333333333333";

export const ASSISTANT_MESSAGE_ID =
  "44444444-4444-4444-8444-444444444444";

export const DOCUMENT_ID =
  "55555555-5555-4555-8555-555555555555";

export const CHUNK_ID =
  "66666666-6666-4666-8666-666666666666";

export const TIMESTAMP =
  "2026-12-04T00:00:00.000Z";

export const citation: Citation = {
  index: 1,
  chunk_id: CHUNK_ID,
  document_id: DOCUMENT_ID,
  filename: "postgresql.txt",
  content: "PostgreSQL is a relational database.",
  source_metadata: {
    line_start: 1,
    line_end: 1,
  },
  score: 0.1,
  vector_score: 0.95,
};

export const conversation: Conversation = {
  id: CONVERSATION_ID,
  workspace_id: WORKSPACE_ID,
  title: "What is PostgreSQL?",
  created_at: TIMESTAMP,
  updated_at: TIMESTAMP,
};

export function makeMessage(
  overrides: Partial<Message> = {},
): Message {
  return {
    id: ASSISTANT_MESSAGE_ID,
    conversation_id: CONVERSATION_ID,
    role: "assistant",
    content: "PostgreSQL is a database [1].",
    status: "completed",
    sources: [citation],
    provider: "gemini",
    model: "test-model",
    fallback_used: false,
    metrics: {
      citation_valid: true,
      total_ms: 100,
    },
    created_at: TIMESTAMP,
    updated_at: TIMESTAMP,
    ...overrides,
  };
}

export const metaEvent: ChatEvent = {
  type: "meta",
  conversation_id: CONVERSATION_ID,
  user_message_id: USER_MESSAGE_ID,
  assistant_message_id: ASSISTANT_MESSAGE_ID,
  status: "pending",
};

export const doneEvent: ChatEvent = {
  type: "done",
  conversation_id: CONVERSATION_ID,
  message_id: ASSISTANT_MESSAGE_ID,
  status: "completed",
  provider: "gemini",
  model: "test-model",
  fallback_used: false,
  refused: false,
  citation_valid: true,
  metrics: {
    citation_valid: true,
    total_ms: 100,
  },
};

export function sseResponse(
  events: ChatEvent[],
): Response {
  return new Response(
    events
      .map(
        (event) =>
          `data: ${JSON.stringify(event)}\n\n`,
      )
      .join(""),
    {
      headers: {
        "Content-Type": "text/event-stream",
      },
    },
  );
}