import json
import os
import time
from time import perf_counter

import httpx

from eval.scripts.config import (
    BASE_URL,
    EVAL_EMAIL,
    EVAL_PASSWORD,
    REQUEST_TIMEOUT,
    WORKSPACE_ID,
)


class EvaluationClient:
    def __init__(self):
        self.client = httpx.Client(
            base_url=BASE_URL,
            timeout=REQUEST_TIMEOUT,
        )

        self.chat_interval_seconds = float(os.getenv("EVAL_CHAT_INTERVAL", "6.5"))

        if self.chat_interval_seconds < 0:
            raise ValueError("Invalid chat interval")

        self.last_chat_started: float | None = None

    def __enter__(self):
        try:
            self.login()
        except Exception:
            self.client.close()
            raise

        return self

    def __exit__(self, *args):
        self.client.close()

    def login(self):
        if not EVAL_EMAIL or not EVAL_PASSWORD:
            raise RuntimeError("Set EVAL_EMAIL and EVAL_PASSWORD first")

        if not WORKSPACE_ID:
            raise RuntimeError("Set EVAL_WORKSPACE_ID first")

        response = self.client.post(
            "/api/auth/login",
            data={
                "username": EVAL_EMAIL,
                "password": EVAL_PASSWORD,
            },
        )

        response.raise_for_status()

        token = response.json()["access_token"]

        self.client.headers["Authorization"] = f"Bearer {token}"

    def request(self, method, path, **kwargs):
        for attempt in range(3):
            response = self.client.request(
                method,
                path,
                **kwargs,
            )

            if response.status_code != 429:
                response.raise_for_status()
                return response

            if attempt == 2:
                response.raise_for_status()

            retry_after = response.headers.get(
                "Retry-After",
                "60",
            )

            try:
                delay = max(float(retry_after), 1)
            except ValueError:
                delay = 60

            time.sleep(delay)

    def list_documents(self):
        return self.request(
            "GET",
            f"/api/workspaces/{WORKSPACE_ID}/documents",
        ).json()

    def search(self, question, mode, top_k=5):
        started = perf_counter()

        response = self.request(
            "POST",
            f"/api/workspaces/{WORKSPACE_ID}/search",
            json={
                "query": question,
                "mode": mode,
                "top_k": top_k,
            },
        )

        result = response.json()

        result["client_latency_ms"] = round(
            (perf_counter() - started) * 1000,
            2,
        )

        return result

    def pace_chat(self):
        if self.last_chat_started is not None:
            elapsed = perf_counter() - self.last_chat_started

            remaining = self.chat_interval_seconds - elapsed

            if remaining > 0:
                time.sleep(remaining)

        self.last_chat_started = perf_counter()

    def chat(self, question, conversation_id=None):
        self.pace_chat()
        started = perf_counter()

        answer = ""
        sources = []
        metadata = {}
        completion = None
        first_text_ms = None

        with self.client.stream(
            "POST",
            f"/api/workspaces/{WORKSPACE_ID}/chat",
            json={
                "question": question,
                "conversation_id": conversation_id,
            },
            headers={
                "Accept": "text/event-stream",
            },
        ) as response:
            if response.is_error:
                response.read()

            response.raise_for_status()

            if "text/event-stream" not in response.headers.get("content-type", ""):
                raise RuntimeError("Expected an SSE response")

            data_lines = []

            for line in response.iter_lines():
                if line.startswith("data:"):
                    data_lines.append(line[5:].lstrip(" "))
                    continue

                if line or not data_lines:
                    continue

                event = json.loads("\n".join(data_lines))

                data_lines.clear()

                event_type = event["type"]

                if event_type == "meta":
                    metadata = event

                elif event_type == "token":
                    text = event["text"]

                    if text and first_text_ms is None:
                        first_text_ms = round(
                            (perf_counter() - started) * 1000,
                            2,
                        )

                    answer += text

                elif event_type == "replace":
                    answer = event["text"]

                elif event_type == "sources":
                    sources = event["sources"]

                elif event_type == "error":
                    raise RuntimeError(
                        event.get(
                            "message",
                            "Generation failed",
                        )
                    )

                elif event_type == "done":
                    completion = event

        if completion is None:
            raise RuntimeError("Stream ended without done event")

        if completion.get("status") != "completed":
            raise RuntimeError("Assistant message was not completed")

        return {
            "conversation_id": metadata.get("conversation_id"),
            "message_id": completion.get("message_id"),
            "answer": answer,
            "sources": sources,
            "provider": completion.get("provider"),
            "model": completion.get("model"),
            "fallback_used": completion.get(
                "fallback_used",
                False,
            ),
            "refused": completion.get("refused", False),
            "citation_valid": completion.get("citation_valid"),
            "metrics": completion.get("metrics", {}),
            "client_ttft_ms": first_text_ms,
            "client_latency_ms": round(
                (perf_counter() - started) * 1000,
                2,
            ),
        }
