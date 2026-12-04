// @vitest-environment jsdom

import {
  act,
  renderHook,
  waitFor,
} from "@testing-library/react";

import {
  beforeEach,
  expect,
  it,
  vi,
} from "vitest";

const mocks = vi.hoisted(() => ({
  chat: vi.fn(),
  listConversations: vi.fn(),
  getConversation: vi.fn(),
  deleteConversation: vi.fn(),
}));

vi.mock("@/lib/api", () => ({
  api: mocks,
}));

import { useChat } from "@/hooks/use-chat";

import {
  ASSISTANT_MESSAGE_ID,
  CONVERSATION_ID,
  WORKSPACE_ID,
  USER_MESSAGE_ID,
  citation,
  conversation,
  doneEvent,
  makeMessage,
  metaEvent,
  sseResponse,
} from "../fixtures";

beforeEach(() => {
  for (const mock of Object.values(mocks)) {
    mock.mockReset();
  }

  mocks.listConversations.mockResolvedValue([]);
  mocks.deleteConversation.mockResolvedValue(undefined);

  mocks.getConversation.mockRejectedValue(
    new Error("History unavailable"),
  );
});

async function createHook() {
  const hook = renderHook(
    () => useChat(WORKSPACE_ID),
  );

  await act(async () => {});

  return hook;
}

it("initializes an empty conversation", async () => {
  const { result } = await createHook();

  expect(result.current.messages).toEqual([]);
  expect(result.current.conversationId).toBeNull();
  expect(result.current.streaming).toBe(false);
});

it("loads the conversation list", async () => {
  mocks.listConversations.mockResolvedValue([
    conversation,
  ]);

  const { result } = await createHook();

  await waitFor(() => {
    expect(result.current.conversations).toEqual([
      conversation,
    ]);
  });
});

it.each([
  "",
  "   ",
  "x".repeat(2001),
])("rejects invalid questions", async (question) => {
  const { result } = await createHook();

  await act(async () => {
    await result.current.sendQuestion(question);
  });

  expect(mocks.chat).not.toHaveBeenCalled();
  expect(result.current.messages).toEqual([]);
});

it("assembles a complete streamed answer", async () => {
  mocks.chat.mockResolvedValue(
    sseResponse([
      metaEvent,
      { type: "token", text: "PostgreSQL is " },
      { type: "token", text: "a database [1]." },
      { type: "sources", sources: [citation] },
      doneEvent,
    ]),
  );

  const { result } = await createHook();

  await act(async () => {
    await result.current.sendQuestion(
      "  What is PostgreSQL?  ",
    );
  });

  expect(result.current.messages).toHaveLength(2);

  const [user, assistant] = result.current.messages;

  expect(user.id).toBe(USER_MESSAGE_ID);
  expect(user.content).toBe("What is PostgreSQL?");

  expect(assistant.id).toBe(ASSISTANT_MESSAGE_ID);
  expect(assistant.status).toBe("completed");

  expect(assistant.content).toBe(
    "PostgreSQL is a database [1].",
  );

  expect(assistant.sources).toEqual([citation]);
  expect(assistant.provider).toBe("gemini");
  expect(assistant.metrics.total_ms).toBe(100);

  expect(result.current.conversationId).toBe(
    CONVERSATION_ID,
  );

  expect(result.current.streaming).toBe(false);
});

it("applies replacement events", async () => {
  mocks.chat.mockResolvedValue(
    sseResponse([
      metaEvent,
      {
        type: "token",
        text: "PostgreSQL database [1][999].",
      },
      {
        type: "replace",
        text: "PostgreSQL database [1].",
      },
      { type: "sources", sources: [citation] },
      doneEvent,
    ]),
  );

  const { result } = await createHook();

  await act(async () => {
    await result.current.sendQuestion(
      "What is PostgreSQL?",
    );
  });

  expect(
    result.current.messages[1].content,
  ).toBe("PostgreSQL database [1].");
});

it("handles a stream error", async () => {
  mocks.chat.mockResolvedValue(
    sseResponse([
      metaEvent,
      { type: "token", text: "Partial text" },
      {
        type: "error",
        message: "Generation failed",
      },
    ]),
  );

  const { result } = await createHook();

  await act(async () => {
    await result.current.sendQuestion("Question");
  });

  expect(result.current.error).toBe(
    "Generation failed",
  );

  expect(
    result.current.messages[1],
  ).toMatchObject({
    status: "failed",
    content: "",
    sources: [],
  });

  expect(result.current.streaming).toBe(false);
});

it("rejects streams without completion", async () => {
  mocks.chat.mockResolvedValue(
    sseResponse([
      metaEvent,
      { type: "token", text: "Incomplete" },
    ]),
  );

  const { result } = await createHook();

  await act(async () => {
    await result.current.sendQuestion("Question");
  });

  expect(result.current.error).toBe(
    "Stream ended before completion",
  );

  expect(
    result.current.messages[1].status,
  ).toBe("failed");
});

it("handles request failures", async () => {
  mocks.chat.mockRejectedValue(
    new Error("Network unavailable"),
  );

  const { result } = await createHook();

  await act(async () => {
    await result.current.sendQuestion("Question");
  });

  expect(result.current.error).toBe(
    "Network unavailable",
  );

  expect(result.current.streaming).toBe(false);
});

it("loads existing conversation history", async () => {
  const messages = [makeMessage()];

  mocks.getConversation.mockResolvedValue({
    ...conversation,
    messages,
  });

  const { result } = await createHook();

  await act(async () => {
    await result.current.loadConversation(
      CONVERSATION_ID,
    );
  });

  expect(result.current.messages).toEqual(messages);

  expect(result.current.conversationId).toBe(
    CONVERSATION_ID,
  );
});

it("rejects history from another workspace", async () => {
  mocks.getConversation.mockResolvedValue({
    ...conversation,
    workspace_id: "another-workspace",
    messages: [],
  });

  const { result } = await createHook();

  await act(async () => {
    await result.current.loadConversation(
      CONVERSATION_ID,
    );
  });

  expect(result.current.error).toBe(
    "Conversation belongs to another workspace",
  );

  expect(result.current.conversationId).toBeNull();
});

it("starts a new conversation", async () => {
  mocks.getConversation.mockResolvedValue({
    ...conversation,
    messages: [makeMessage()],
  });

  const { result } = await createHook();

  await act(async () => {
    await result.current.loadConversation(
      CONVERSATION_ID,
    );
  });

  act(() => {
    result.current.newConversation();
  });

  expect(result.current.messages).toEqual([]);
  expect(result.current.conversationId).toBeNull();
});

it("deletes the selected conversation", async () => {
  mocks.listConversations.mockResolvedValue([
    conversation,
  ]);

  mocks.getConversation.mockResolvedValue({
    ...conversation,
    messages: [makeMessage()],
  });

  const { result } = await createHook();

  await act(async () => {
    await result.current.loadConversation(
      CONVERSATION_ID,
    );
  });

  await act(async () => {
    await result.current.deleteConversation(
      CONVERSATION_ID,
    );
  });

  expect(
    mocks.deleteConversation,
  ).toHaveBeenCalledWith(CONVERSATION_ID);

  expect(result.current.conversations).toEqual([]);
  expect(result.current.messages).toEqual([]);
  expect(result.current.conversationId).toBeNull();
});

it("reconciles a failed stream with stored history", async () => {
  const savedMessages = [
    makeMessage({
      content: "Persisted answer [1].",
    }),
  ];

  mocks.chat.mockResolvedValue(
    sseResponse([
      metaEvent,
      {
        type: "error",
        message: "Connection interrupted",
      },
    ]),
  );

  mocks.getConversation.mockResolvedValue({
    ...conversation,
    messages: savedMessages,
  });

  const { result } = await createHook();

  await act(async () => {
    await result.current.sendQuestion("Question");
  });

  expect(
    mocks.getConversation,
  ).toHaveBeenCalledWith(CONVERSATION_ID);

  expect(result.current.messages).toEqual(
    savedMessages,
  );
});

it("cancels an active request", async () => {
  mocks.chat.mockImplementation(
    (
      _workspaceId: string,
      _data: unknown,
      signal: AbortSignal,
    ) =>
      new Promise<Response>((_resolve, reject) => {
        signal.addEventListener(
          "abort",
          () => reject(
            new DOMException("Aborted", "AbortError"),
          ),
          { once: true },
        );
      }),
  );

  const { result } = await createHook();

  let pending!: Promise<void>;

  act(() => {
    pending = result.current.sendQuestion(
      "What is PostgreSQL?",
    );
  });

  expect(result.current.streaming).toBe(true);

  await act(async () => {
    result.current.stopGeneration();
    await pending;
  });

  expect(result.current.streaming).toBe(false);

  expect(
    result.current.messages[1].status,
  ).toBe("cancelled");

  expect(result.current.error).toBe("");
});

it("prevents overlapping chat requests", async () => {
  mocks.chat.mockImplementation(
    (
      _workspaceId: string,
      _data: unknown,
      signal: AbortSignal,
    ) =>
      new Promise<Response>((_resolve, reject) => {
        signal.addEventListener(
          "abort",
          () => reject(new Error("Cancelled")),
          { once: true },
        );
      }),
  );

  const { result } = await createHook();

  let pending!: Promise<void>;

  act(() => {
    pending = result.current.sendQuestion(
      "First question",
    );
  });

  await act(async () => {
    await result.current.sendQuestion(
      "Second question",
    );
  });

  expect(mocks.chat).toHaveBeenCalledOnce();

  await act(async () => {
    result.current.stopGeneration();
    await pending;
  });
});