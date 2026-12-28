"""Runs the real client against a tiny local HTTP server that imitates Ollama.

This checks what is actually sent over the wire, which mocking LiteLLM would not.
"""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from docquorum.config import Settings
from docquorum.llm import LLMError, LLMRequest, Message
from docquorum.llm.litellm_client import LiteLLMClient
from docquorum.rag import LiteLLMEmbedder

SCHEMA = {"type": "object", "properties": {"total": {"type": "number"}}, "required": ["total"]}


@pytest.fixture
def ollama():
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            self.server.received.append((self.path, body))
            if self.path == "/api/embed":
                self.respond(
                    {"model": body["model"], "embeddings": [[0.5, 1.0]] * len(body["input"])}
                )
                return
            reply = {
                "model": body["model"],
                "created_at": "2026-01-01T00:00:00Z",
                "message": {"role": "assistant", "content": self.server.content},
                "done": True,
                "done_reason": self.server.done_reason,
                "prompt_eval_count": 11,
                "eval_count": 7,
            }
            self.respond(reply)

        def respond(self, reply):
            payload = json.dumps(reply).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    server.received, server.content, server.done_reason = [], '{"total": 5}', "stop"
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


def client_for(server) -> LiteLLMClient:
    url = f"http://127.0.0.1:{server.server_port}"
    return LiteLLMClient(Settings(_env_file=None, ollama_base_url=url))


def request(model: str) -> LLMRequest:
    return LLMRequest(
        model=model, messages=(Message(role="user", content="Toplam: 5"),), json_schema=SCHEMA
    )


def test_sends_schema_context_size_and_disables_thinking(ollama):
    response = client_for(ollama).complete(request("ollama_chat/qwen3.5:9b"))

    path, body = ollama.received[0]
    assert path == "/api/chat"
    assert body["model"] == "qwen3.5:9b"
    assert body["format"] == SCHEMA
    assert body["think"] is False
    assert body["options"]["num_ctx"] == 8192
    assert body["options"]["num_predict"] == 2048
    assert body["options"]["temperature"] == 0
    assert response.text == '{"total": 5}'
    assert (response.prompt_tokens, response.completion_tokens) == (11, 7)


def test_gpt_oss_uses_low_reasoning(ollama):
    client_for(ollama).complete(request("ollama_chat/gpt-oss:20b"))
    assert ollama.received[0][1]["think"] == "low"


def test_truncated_answer_is_an_error(ollama):
    ollama.done_reason = "length"
    with pytest.raises(LLMError, match="cut off"):
        client_for(ollama).complete(request("ollama_chat/qwen3.5:9b"))


def test_empty_answer_is_an_error(ollama):
    ollama.content = ""
    with pytest.raises(LLMError, match="empty"):
        client_for(ollama).complete(request("ollama_chat/qwen3.5:9b"))


def test_embeddings_are_requested_in_batches(ollama):
    url = f"http://127.0.0.1:{ollama.server_port}"
    embedder = LiteLLMEmbedder(Settings(_env_file=None, ollama_base_url=url))

    vectors = embedder.embed(["metin"] * 40)

    assert vectors == [[0.5, 1.0]] * 40
    batches = [len(body["input"]) for path, body in ollama.received if path == "/api/embed"]
    assert batches == [32, 8]


def test_too_long_input_is_refused_before_sending(ollama):
    long = LLMRequest(
        model="ollama_chat/qwen3.5:9b", messages=(Message(role="user", content="x" * 20_000),)
    )
    with pytest.raises(LLMError, match="too long"):
        client_for(ollama).complete(long)
    assert not ollama.received


def test_unreachable_server_is_an_llm_error():
    settings = Settings(_env_file=None, ollama_base_url="http://127.0.0.1:9")
    with pytest.raises(LLMError):
        LiteLLMClient(settings).complete(request("ollama_chat/qwen3.5:9b"))
