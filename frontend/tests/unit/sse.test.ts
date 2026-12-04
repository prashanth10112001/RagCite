import {
  describe,
  expect,
  it,
  vi,
} from "vitest";

import { parseSSE } from "@/lib/sse";
import { sseResponse } from "../fixtures";

function makeResponse(
  chunks: Uint8Array[],
): Response {
  const body = new ReadableStream<Uint8Array>({
    start(controller) {
      for (const chunk of chunks) {
        controller.enqueue(chunk);
      }

      controller.close();
    },
  });

  return new Response(body, {
    headers: {
      "Content-Type": "text/event-stream",
    },
  });
}

function fromText(value: string) {
  return makeResponse([
    new TextEncoder().encode(value),
  ]);
}

async function collect(response: Response) {
  const events = [];

  for await (const event of parseSSE(response)) {
    events.push(event);
  }

  return events;
}

describe("parseSSE", () => {
  it("parses one event", async () => {
    const events = await collect(
      sseResponse([
        { type: "token", text: "Hello" },
      ]),
    );

    expect(events).toEqual([
      { type: "token", text: "Hello" },
    ]);
  });

  it("parses multiple events", async () => {
    const input = [
      { type: "token", text: "Hello" },
      { type: "token", text: " world" },
    ] as const;

    expect(
      await collect(sseResponse([...input])),
    ).toEqual(input);
  });

  it("handles fragmented JSON", async () => {
    const encoder = new TextEncoder();

    const chunks = [
      'data: {"type":"tok',
      'en","text":"Hello"}',
      "\n",
      "\n",
    ].map((value) => encoder.encode(value));

    expect(
      await collect(makeResponse(chunks)),
    ).toEqual([
      { type: "token", text: "Hello" },
    ]);
  });

  it("handles fragmented UTF-8 characters", async () => {
    const input =
      'data: {"type":"token","text":"₹ తెలుగు"}\n\n';

    const encoded = new TextEncoder().encode(input);

    const chunks = Array.from(
      encoded,
      (value) => Uint8Array.of(value),
    );

    expect(
      await collect(makeResponse(chunks)),
    ).toEqual([
      { type: "token", text: "₹ తెలుగు" },
    ]);
  });

  it("ignores heartbeat comments", async () => {
    const response = fromText(
      ': heartbeat\n\n' +
      'data: {"type":"token","text":"Hello"}\n\n',
    );

    expect(await collect(response)).toEqual([
      { type: "token", text: "Hello" },
    ]);
  });

  it("supports CRLF separators", async () => {
    const response = fromText(
      'data: {"type":"token","text":"Hello"}\r\n\r\n',
    );

    expect(await collect(response)).toHaveLength(1);
  });

  it("supports multiline data fields", async () => {
    const response = fromText(
      'data: {"type":"token",\n' +
      'data: "text":"Hello"}\n\n',
    );

    expect(await collect(response)).toEqual([
      { type: "token", text: "Hello" },
    ]);
  });

  it("ignores unrelated SSE fields", async () => {
    const response = fromText(
      "id: 1\n" +
      'data: {"type":"token","text":"Hello"}\n\n',
    );

    expect(await collect(response)).toHaveLength(1);
  });

  it("rejects malformed JSON", async () => {
    await expect(
      collect(fromText("data: invalid-json\n\n")),
    ).rejects.toThrow();
  });

  it("rejects missing event type", async () => {
    await expect(
      collect(fromText('data: {"text":"Hello"}\n\n')),
    ).rejects.toThrow("Invalid stream event");
  });

  it("rejects non-string event type", async () => {
    await expect(
      collect(fromText('data: {"type":123}\n\n')),
    ).rejects.toThrow("Invalid stream event");
  });

  it("rejects an empty response body", async () => {
    await expect(
      collect(new Response(null)),
    ).rejects.toThrow("Empty streaming response");
  });

  it("rejects a non-SSE content type", async () => {
    await expect(
      collect(Response.json({ message: "Hello" })),
    ).rejects.toThrow(
      "Unexpected streaming response",
    );
  });

  it("ignores an incomplete trailing frame", async () => {
    const response = fromText(
      'data: {"type":"token","text":"Complete"}\n\n' +
      'data: {"type":"token","text":"Incomplete"',
    );

    expect(await collect(response)).toEqual([
      { type: "token", text: "Complete" },
    ]);
  });

  it("cancels the reader on early termination", async () => {
    const cancel = vi.fn();

    const body = new ReadableStream<Uint8Array>({
      start(controller) {
        controller.enqueue(
          new TextEncoder().encode(
            'data: {"type":"token","text":"Hello"}\n\n',
          ),
        );
      },

      cancel,
    });

    const response = new Response(body, {
      headers: {
        "Content-Type": "text/event-stream",
      },
    });

    for await (const event of parseSSE(response)) {
      expect(event.type).toBe("token");
      break;
    }

    expect(cancel).toHaveBeenCalledOnce();
    expect(body.locked).toBe(false);
  });
});