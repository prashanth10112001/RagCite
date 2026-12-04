import type { ChatEvent } from "@/types/api";

export async function* parseSSE(
  response: Response,
): AsyncGenerator<ChatEvent> {
  if (!response.body) {
    throw new Error("Empty streaming response");
  }

  const contentType =
    response.headers.get("content-type");

  if (
    !contentType?.includes("text/event-stream")
  ) {
    throw new Error("Unexpected streaming response");
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();

  let buffer = "";

  try {
    while (true) {
      const { done, value } = await reader.read();

      buffer += done
        ? decoder.decode()
        : decoder.decode(value, {
            stream: true,
          });

      while (true) {
        const separator = /\r?\n\r?\n/.exec(buffer);

        if (!separator) break;

        const frame = buffer.slice(
          0,
          separator.index,
        );

        buffer = buffer.slice(
          separator.index + separator[0].length,
        );

        const data = frame
          .split(/\r?\n/)
          .filter((line) =>
            line.startsWith("data:"),
          )
          .map((line) =>
            line.slice(5).replace(/^ /, ""),
          )
          .join("\n");

        // Ignore SSE heartbeat comments.
        if (!data) continue;

        const event = JSON.parse(data);

        if (typeof event.type !== "string") {
          throw new Error("Invalid stream event");
        }

        yield event as ChatEvent;
      }

      if (done) break;
    }
  } finally {
    await reader.cancel().catch(() => {});
    reader.releaseLock();
  }
}