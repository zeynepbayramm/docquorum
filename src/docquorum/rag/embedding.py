"""Turns text into vectors, through the same provider layer as the language models."""

from typing import Protocol

from docquorum.config import Settings
from docquorum.llm import LLMError


class Embedder(Protocol):
    name: str

    def embed(self, texts: list[str]) -> list[list[float]]: ...


class LiteLLMEmbedder:
    def __init__(self, settings: Settings) -> None:
        self.name = settings.embedding_model
        self._settings = settings

    def embed(self, texts: list[str]) -> list[list[float]]:
        import litellm  # slow to load

        litellm.suppress_debug_info = True
        local = self.name.startswith("ollama/")
        vectors: list[list[float]] = []
        for start in range(0, len(texts), 32):
            try:
                response = litellm.embedding(
                    model=self.name,
                    input=texts[start : start + 32],
                    timeout=self._settings.timeout_seconds,
                    api_base=self._settings.ollama_base_url if local else None,
                )
            except Exception as error:  # LiteLLM raises many provider-specific types
                raise LLMError(f"{self.name}: {error}") from error
            vectors += [item["embedding"] for item in response.data]
        return vectors
