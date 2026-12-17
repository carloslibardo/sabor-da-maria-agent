"""A local stand-in for the Anthropic Messages API that plays a script.

A step is either a list of tool calls ``[(name, input), ...]`` or a reply text. A step may also be a function that receives
the request and returns one of the two, so a reply can quote what a tool really answered.
"""

from __future__ import annotations

import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TOOL_OF_THE_PLUGIN = "pantry_view"


def last_tool_result(request: dict) -> str:
    for message in reversed(request["messages"]):
        content = message.get("content")
        if isinstance(content, list):
            for block in reversed(content):
                if block.get("type") == "tool_result":
                    inner = block.get("content")
                    return inner if isinstance(inner, str) else "".join(p.get("text", "") for p in inner or [])
    return ""


def last_user_text(request: dict) -> str:
    for message in reversed(request["messages"]):
        if message.get("role") == "user":
            content = message.get("content")
            if isinstance(content, str):
                return content
            texts = [b.get("text", "") for b in content if b.get("type") == "text"]
            if texts:
                return "\n".join(texts)
    return ""


class StubModel:
    def __init__(self):
        self.script: list = []
        self.requests: list[dict] = []
        self.other_calls = 0
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):
                body = json.dumps({"data": [{"id": "claude-opus-5-5", "type": "model", "display_name": "stub"}]}).encode()
                self._send(body, "application/json")

            def do_POST(self):
                request = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                if not self.path.split("?")[0].endswith("/messages"):
                    self._send(json.dumps({"input_tokens": 10}).encode(), "application/json")
                    return
                content = outer._answer(request)
                if request.get("stream"):
                    self._send(_sse(request, content), "text/event-stream")
                else:
                    self._send(json.dumps(_message(request, content)).encode(), "application/json")

            def _send(self, body: bytes, kind: str):
                self.send_response(200)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        # Hermes only trusts another address for this provider when the path says it speaks the Anthropic protocol.
        self.url = f"http://127.0.0.1:{self.server.server_port}/anthropic"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()

    def _answer(self, request: dict) -> list[dict]:
        names = {t.get("name") for t in request.get("tools") or []}
        if TOOL_OF_THE_PLUGIN not in names:  # titles, summaries and other side calls of Hermes
            self.other_calls += 1
            return [{"type": "text", "text": "ok"}]
        self.requests.append(request)
        if not self.script:
            return [{"type": "text", "text": "(fim do roteiro)"}]
        step = self.script.pop(0)
        step = step(request) if callable(step) else step
        if isinstance(step, str):
            return [{"type": "text", "text": step}]
        number = len(self.requests)
        return [
            {"type": "tool_use", "id": f"toolu_{number}_{i}", "name": name, "input": args} for i, (name, args) in enumerate(step)
        ]


def _message(request: dict, content: list[dict]) -> dict:
    return {
        "id": "msg_stub",
        "type": "message",
        "role": "assistant",
        "model": request.get("model"),
        "content": content,
        "stop_reason": "tool_use" if any(b["type"] == "tool_use" for b in content) else "end_turn",
        "stop_sequence": None,
        "usage": {"input_tokens": 10, "output_tokens": 5},
    }


def _sse(request: dict, content: list[dict]) -> bytes:
    full = _message(request, content)
    events: list[dict] = [{"type": "message_start", "message": full | {"content": [], "stop_reason": None}}]
    for index, block in enumerate(content):
        if block["type"] == "text":
            events.append({"type": "content_block_start", "index": index, "content_block": {"type": "text", "text": ""}})
            events.append({"type": "content_block_delta", "index": index, "delta": {"type": "text_delta", "text": block["text"]}})
        else:
            events.append({"type": "content_block_start", "index": index, "content_block": block | {"input": {}}})
            partial = json.dumps(block["input"], ensure_ascii=False)
            events.append(
                {"type": "content_block_delta", "index": index, "delta": {"type": "input_json_delta", "partial_json": partial}}
            )
        events.append({"type": "content_block_stop", "index": index})
    stop = {
        "type": "message_delta",
        "delta": {"stop_reason": full["stop_reason"], "stop_sequence": None},
        "usage": {"output_tokens": 5},
    }
    events += [stop, {"type": "message_stop"}]
    return "".join(f"event: {e['type']}\ndata: {json.dumps(e, ensure_ascii=False)}\n\n" for e in events).encode()


def amount_after(label: str, text: str) -> str:
    """The first R$ amount that follows ``label`` in a tool answer."""
    found = re.search(re.escape(label) + r".*?(R\$ ?\d[\d.]*,\d{2})", text, re.DOTALL)
    return found.group(1) if found else "R$ 0,00"
