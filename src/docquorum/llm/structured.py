"""Turns model answers into validated Pydantic objects."""

import re

from pydantic import BaseModel, ValidationError

from docquorum.llm.base import LLMClient, LLMError, LLMRequest, Message

_CODE_FENCE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.DOTALL)


class StructuredOutputError(LLMError):
    """The model did not produce valid data, even after being shown its mistake."""


def generate_structured[T: BaseModel](
    client: LLMClient,
    model: str,
    messages: list[Message],
    schema: type[T],
    max_repairs: int = 1,
) -> T:
    """Ask for `schema`; on invalid output, show the model the errors and retry."""
    conversation = list(messages)
    for attempt in range(max_repairs + 1):
        response = client.complete(
            LLMRequest(
                model=model,
                messages=tuple(conversation),
                json_schema=schema.model_json_schema(),
            )
        )
        try:
            return schema.model_validate_json(_strip_code_fence(response.text))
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
