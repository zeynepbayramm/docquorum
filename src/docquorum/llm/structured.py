"""Turns model answers into validated Pydantic objects."""

import re
from dataclasses import dataclass

from pydantic import BaseModel, ValidationError

from docquorum.llm.base import LLMClient, LLMError, LLMRequest, Message

_CODE_FENCE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.DOTALL)


class StructuredOutputError(LLMError):
    """The model did not produce valid data, even after being shown its mistake."""


@dataclass(frozen=True)
class Structured[T: BaseModel]:
    value: T
    calls: int
    latency_seconds: float
    tokens: int  # prompt and answer together


def generate_structured[T: BaseModel](
    client: LLMClient,
    model: str,
    messages: list[Message],
    schema: type[T],
    max_repairs: int = 1,
) -> Structured[T]:
    """Ask for `schema`; on invalid output, show the model the errors and retry."""
    conversation = list(messages)
    latency = 0.0
    tokens = 0
    for attempt in range(max_repairs + 1):
        response = client.complete(
            LLMRequest(
                model=model,
                messages=tuple(conversation),
                json_schema=schema.model_json_schema(),
            )
        )
        latency += response.latency_seconds
        tokens += response.prompt_tokens + response.completion_tokens
        try:
            value = schema.model_validate_json(_strip_code_fence(response.text))
            return Structured(
                value=value, calls=attempt + 1, latency_seconds=latency, tokens=tokens
            )
        except ValidationError as error:
            if attempt == max_repairs:
                raise StructuredOutputError(
                    f"{model}: invalid {schema.__name__} after {attempt + 1} attempts: {error}"
                ) from error
            conversation += [
                Message(role="assistant", content=response.text),
                Message(
                    role="user",
                    content=(
                        f"That answer did not match the required format:\n{error}\n"
                        "Return only the corrected JSON."
                    ),
                ),
            ]
    raise AssertionError("unreachable")


def _strip_code_fence(text: str) -> str:
    text = text.strip()
    match = _CODE_FENCE.match(text)
    return match.group(1) if match else text
