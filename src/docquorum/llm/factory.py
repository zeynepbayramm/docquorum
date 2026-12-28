"""Builds the client the application uses."""

from docquorum.config import Settings
from docquorum.llm.base import LLMClient
from docquorum.llm.cache import CachedClient
from docquorum.llm.litellm_client import LiteLLMClient


def build_client(settings: Settings) -> LLMClient:
    client = LiteLLMClient(settings)
    if not settings.cache_enabled:
        return client
    namespace = f"ctx={settings.context_tokens};out={settings.max_output_tokens}"
    return CachedClient(client, settings.cache_path, namespace)
