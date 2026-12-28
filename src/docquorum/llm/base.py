"""The small interface every model client implements."""

from typing import Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict


class LLMError(RuntimeError):
    """A model call failed: server down, unknown model, timeout, quota and so on."""


class Message(BaseModel):
    model_config = ConfigDict(frozen=True)

    role: Literal["system", "user", "assistant"]
    content: str


class LLMRequest(BaseModel):
    """Everything that can influence an answer. The cache key is derived from it."""

    model_config = ConfigDict(frozen=True)

    model: str
    messages: tuple[Message, ...]
    json_schema: dict[str, Any] | None = None
    temperature: float = 0.0


class LLMResponse(BaseModel):
    text: str
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    # Time of the original call. A cached answer keeps it, so evaluation runs
    # still report what the answer really cost.
    latency_seconds: float = 0.0
    cached: bool = False


class LLMClient(Protocol):
    def complete(self, request: LLMRequest) -> LLMResponse: ...
