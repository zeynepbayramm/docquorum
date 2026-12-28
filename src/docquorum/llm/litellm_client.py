"""The real client. LiteLLM gives local and cloud models one common interface."""

import time
from typing import Any

from docquorum.config import Settings
from docquorum.llm.base import LLMError, LLMRequest, LLMResponse

_RETRY_PAUSE_SECONDS = 2.0


class LiteLLMClient:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def complete(self, request: LLMRequest) -> LLMResponse:
        self._check_length(request)
        # Imported here because LiteLLM is slow to load and tests rarely need it.
        import litellm

        litellm.suppress_debug_info = True  # errors are reported through LLMError

        started = time.perf_counter()
        try:
            raw = self._call(request)
        except Exception as error:  # LiteLLM raises many provider-specific types
            raise LLMError(f"{request.model}: {error}") from error
        elapsed = time.perf_counter() - started

        choice = raw.choices[0]
        text = choice.message.content or ""
        if choice.finish_reason == "length":
            raise LLMError(
                f"{request.model}: the answer was cut off. "
                "Raise DOCQUORUM_MAX_OUTPUT_TOKENS or DOCQUORUM_CONTEXT_TOKENS."
            )
        if not text.strip():
            raise LLMError(f"{request.model}: the model returned an empty answer.")

        usage = getattr(raw, "usage", None)
        return LLMResponse(
            text=text,
            model=request.model,
            prompt_tokens=getattr(usage, "prompt_tokens", 0) or 0,
            completion_tokens=getattr(usage, "completion_tokens", 0) or 0,
            latency_seconds=elapsed,
        )

    def _call(self, request: LLMRequest) -> Any:
        """Retry once: Ollama restarts a crashed model server on the next request."""
        import litellm

        arguments = self._arguments(request)
        try:
            return litellm.completion(**arguments)
        except (litellm.InternalServerError, litellm.ServiceUnavailableError):
            time.sleep(_RETRY_PAUSE_SECONDS)
            return litellm.completion(**arguments)

    def _check_length(self, request: LLMRequest) -> None:
        """Fail loudly instead of letting Ollama drop the start of a long document."""
        if not request.model.startswith("ollama_chat/"):
            return
        # A token is roughly three characters in Turkish and more in English.
        limit = 3 * (self._settings.context_tokens - self._settings.max_output_tokens)
        length = sum(len(message.content) for message in request.messages)
        if length > limit:
            raise LLMError(
                f"The document is too long for {request.model} ({length} characters, limit "
                f"about {limit}). Raise DOCQUORUM_CONTEXT_TOKENS."
            )

    def _arguments(self, request: LLMRequest) -> dict[str, Any]:
        arguments: dict[str, Any] = {
            "model": request.model,
            "messages": [message.model_dump() for message in request.messages],
            "temperature": request.temperature,
            "max_tokens": self._settings.max_output_tokens,
            "timeout": self._settings.timeout_seconds,
        }
        if request.json_schema is not None:
            arguments["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "answer", "schema": request.json_schema},
            }
        if request.model.startswith("ollama_chat/"):
            arguments["api_base"] = self._settings.ollama_base_url
            # Set the window explicitly: Ollama silently drops text beyond its default.
            arguments["num_ctx"] = self._settings.context_tokens
            # Extraction needs copying, not long reasoning. gpt-oss cannot turn
            # reasoning off, so it gets the lowest level instead.
            arguments["reasoning_effort"] = "low" if "gpt-oss" in request.model else "none"
        return arguments
