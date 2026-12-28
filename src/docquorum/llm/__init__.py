"""Access to language models, independent of any provider."""

from docquorum.llm.base import LLMClient, LLMError, LLMRequest, LLMResponse, Message
from docquorum.llm.cache import CachedClient
from docquorum.llm.factory import build_client
from docquorum.llm.fake import FakeClient
from docquorum.llm.structured import StructuredOutputError, generate_structured

__all__ = [
    "CachedClient",
    "FakeClient",
    "LLMClient",
    "LLMError",
    "LLMRequest",
    "LLMResponse",
    "Message",
    "StructuredOutputError",
    "build_client",
    "generate_structured",
]
