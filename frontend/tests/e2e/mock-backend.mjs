import { createServer } from "node:http";
import { randomUUID } from "node:crypto";

const HOST = "127.0.0.1";
const PORT = 8101;

const TOKEN = "ragcite-browser-test-token";

const USER = {
  id: randomUUID(),
  email: "browser@example.com",
  created_at: new Date().toISOString(),
};

const workspaces = [];
const documents = [];
const conversations = [];

function now() {
  return new Date().toISOString();
}

function json(response, status, data) {
  response.writeHead(status, {
    "Content-Type": "application/json",
    "Cache-Control": "no-store",
  });

  response.end(JSON.stringify(data));
}

function noContent(response) {
  response.writeHead(204);
  response.end();
}

async function readBody(request) {
  const chunks = [];

  for await (const chunk of request) {
    chunks.push(chunk);
  }

  return Buffer.concat(chunks).toString("utf8");
}

async function readJson(request) {
  return JSON.parse(
    (await readBody(request)) || "{}",
  );
}

function makeMessage(
  id,
  conversationId,
  role,
  content,
  sources = [],
) {
  return {
    id,
    conversation_id: conversationId,
    role,
    content,
    status: "completed",
    sources,
    provider: role === "assistant" ? "gemini" : null,
    model: role === "assistant" ? "test-model" : null,
    fallback_used: false,
    metrics: {
      total_ms: 150,
      citation_valid: true,
    },
    created_at: now(),
    updated_at: now(),
  };
}

const server = createServer(
  async (request, response) => {
    try {
      const url = new URL(
        request.url,
        `http://${HOST}:${PORT}`,
      );

      const path = url.pathname;
      const method = request.method;

      if (path === "/health") {
        return json(response, 200, {
          status: "healthy",
        });
      }

      if (
        path === "/api/auth/register" &&
        method === "POST"
      ) {
        const body = await readJson(request);

        return json(response, 201, {
          ...USER,
          email: body.email,
        });
      }

      if (
        path === "/api/auth/login" &&
        method === "POST"
      ) {
        const form = new URLSearchParams(
          await readBody(request),
        );

        if (
          form.get("password") !==
          "browser-test-password"
        ) {
          return json(response, 401, {
            detail: "Invalid credentials",
          });
        }

        return json(response, 200, {
          access_token: TOKEN,
          token_type: "bearer",
        });
      }

      if (
        request.headers.authorization !==
        `Bearer ${TOKEN}`
      ) {
        return json(response, 401, {
          detail: "Authentication required",
        });
      }

      if (path === "/api/auth/me") {
        return json(response, 200, USER);
      }

      if (path === "/api/workspaces") {
        if (method === "GET") {
          return json(response, 200, workspaces);
        }

        if (method === "POST") {
          const body = await readJson(request);

          const workspace = {
            id: randomUUID(),
            user_id: USER.id,
            name: body.name,
            created_at: now(),
            updated_at: now(),
          };

          workspaces.unshift(workspace);

          return json(response, 201, workspace);
        }
      }

      const workspaceMatch = path.match(
        /^\/api\/workspaces\/([^/]+)(?:\/([^/]+))?$/,
      );

      if (workspaceMatch) {
        const [, id, operation] = workspaceMatch;

        const workspace = workspaces.find(
          (item) => item.id === id,
        );

        if (!workspace) {
          return json(response, 404, {
            detail: "Workspace not found",
          });
        }

        if (!operation && method === "GET") {
          return json(response, 200, workspace);
        }

        if (!operation && method === "DELETE") {
          workspaces.splice(
            workspaces.indexOf(workspace),
            1,
          );

          return noContent(response);
        }

        if (operation === "documents") {
          if (method === "GET") {
            const items = documents.filter(
              (item) => item.workspace_id === id,
            );

            for (const item of items) {
              if (item.status === "processing") {
                item.status = "ready";
                item.chunk_count = 1;
              }
            }

            return json(response, 200, items);
          }

          if (method === "POST") {
            const body = await readBody(request);

            const filename =
              /filename="([^"]+)"/.exec(body)?.[1] ??
              "document.txt";

            const document = {
              id: randomUUID(),
              workspace_id: id,
              filename,
              file_type: "txt",
              file_size: Buffer.byteLength(body),
              status: "processing",
              error_reason: null,
              chunk_count: 0,
              created_at: now(),
              updated_at: now(),
            };

            documents.push(document);

            return json(response, 202, {
              document_id: document.id,
              filename,
              status: "queued",
              duplicate: false,
            });
          }
        }

        if (
          operation === "conversations" &&
          method === "GET"
        ) {
          return json(
            response,
            200,
            conversations
              .filter(
                (item) => item.workspace_id === id,
              )
              .map((item) => ({
                id: item.id,
                workspace_id: item.workspace_id,
                title: item.title,
                created_at: item.created_at,
                updated_at: item.updated_at,
              })),
          );
        }

        if (
          operation === "chat" &&
          method === "POST"
        ) {
          const body = await readJson(request);

          let conversation = conversations.find(
            (item) =>
              item.id === body.conversation_id &&
              item.workspace_id === id,
          );

          if (!conversation) {
            conversation = {
              id: randomUUID(),
              workspace_id: id,
              title: body.question,
              created_at: now(),
              updated_at: now(),
              messages: [],
            };

            conversations.unshift(conversation);
          }

          const document = documents.find(
            (item) =>
              item.workspace_id === id &&
              item.status === "ready",
          );

          const source = {
            index: 1,
            chunk_id: randomUUID(),
            document_id:
              document?.id ?? randomUUID(),
            filename:
              document?.filename ?? "database.txt",
            content:
              "PostgreSQL is a relational database.",
            source_metadata: {
              line_start: 1,
              line_end: 1,
            },
            score: 0.1,
            vector_score: 0.95,
          };

          const userMessageId = randomUUID();
          const assistantMessageId = randomUUID();

          const answer =
            "PostgreSQL is a relational database [1].";

          conversation.messages.push(
            makeMessage(
              userMessageId,
              conversation.id,
              "user",
              body.question,
            ),

            makeMessage(
              assistantMessageId,
              conversation.id,
              "assistant",
              answer,
              [source],
            ),
          );

          response.writeHead(200, {
            "Content-Type": "text/event-stream",
            "Cache-Control": "no-store",
            "X-Accel-Buffering": "no",
          });

          function send(event) {
            response.write(
              `data: ${JSON.stringify(event)}\n\n`,
            );
          }

          send({
            type: "meta",
            conversation_id: conversation.id,
            user_message_id: userMessageId,
            assistant_message_id: assistantMessageId,
            status: "pending",
          });

          send({
            type: "token",
            text: "PostgreSQL is ",
          });

          await new Promise(
            (resolve) => setTimeout(resolve, 100),
          );

          send({
            type: "token",
            text: "a relational database [1].",
          });

          send({
            type: "sources",
            sources: [source],
          });

          send({
            type: "done",
            conversation_id: conversation.id,
            message_id: assistantMessageId,
            status: "completed",
            provider: "gemini",
            model: "test-model",
            fallback_used: false,
            refused: false,
            citation_valid: true,
            metrics: {
              total_ms: 150,
              citation_valid: true,
            },
          });

          response.end();
          return;
        }
      }

      const documentMatch = path.match(
        /^\/api\/documents\/([^/]+)(?:\/status)?$/,
      );

      if (documentMatch) {
        const document = documents.find(
          (item) => item.id === documentMatch[1],
        );

        if (!document) {
          return json(response, 404, {
            detail: "Document not found",
          });
        }

        if (method === "GET") {
          return json(response, 200, document);
        }

        if (method === "DELETE") {
          documents.splice(
            documents.indexOf(document),
            1,
          );

          return noContent(response);
        }
      }

      const conversationMatch = path.match(
        /^\/api\/conversations\/([^/]+)$/,
      );

      if (conversationMatch) {
        const conversation = conversations.find(
          (item) => item.id === conversationMatch[1],
        );

        if (!conversation) {
          return json(response, 404, {
            detail: "Conversation not found",
          });
        }

        if (method === "GET") {
          return json(response, 200, conversation);
        }

        if (method === "DELETE") {
          conversations.splice(
            conversations.indexOf(conversation),
            1,
          );

          return noContent(response);
        }
      }

      return json(response, 404, {
        detail: "Mock endpoint not found",
      });
    } catch (error) {
      console.error(error);

      if (!response.headersSent) {
        json(response, 500, {
          detail: "Mock backend error",
        });
      } else {
        response.end();
      }
    }
  },
);

server.listen(PORT, HOST, () => {
  console.log(
    `Mock backend running on http://${HOST}:${PORT}`,
  );
});