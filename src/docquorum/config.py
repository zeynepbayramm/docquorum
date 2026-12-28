"""Application settings, read from environment variables or a .env file."""

from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="DOCQUORUM_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # A and B come from different model families so that their mistakes differ.
    # C reuses A's model with a different prompt, which costs no extra download.
    extractor_a_model: str = "ollama_chat/qwen3.5:9b"
    extractor_b_model: str = "ollama_chat/gemma4:e4b-it-q4_K_M"
    extractor_c_model: str = "ollama_chat/qwen3.5:9b"
    extractor_c_style: Literal["direct", "evidence_first"] = "evidence_first"
    # The judge belongs to a third family so it does not favour its own relatives.
    judge_model: str = "ollama_chat/gpt-oss:20b"
    verifier_model: str = "ollama_chat/gpt-oss:20b"
    summarizer_model: str = "ollama_chat/qwen3.5:9b"
    # Answers questions about documents and writes quizzes.
    assistant_model: str = "ollama_chat/qwen3.5:9b"
    embedding_model: str = "ollama/bge-m3"

    ollama_base_url: str = "http://localhost:11434"
    context_tokens: int = Field(default=8192, ge=1024)
    max_output_tokens: int = Field(default=2048, ge=64)
    timeout_seconds: float = Field(default=300, gt=0)

    cache_enabled: bool = True
    cache_path: Path = Path("data/llm_cache.sqlite")
    database_url: str = "sqlite:///data/docquorum.sqlite"
    index_path: Path = Path("data/index")

    def models_by_role(self) -> dict[str, str]:
        return {
            "extractor A": self.extractor_a_model,
            "extractor B": self.extractor_b_model,
            "extractor C": self.extractor_c_model,
            "verifier": self.verifier_model,
            "judge": self.judge_model,
            "summarizer": self.summarizer_model,
            "assistant": self.assistant_model,
        }
