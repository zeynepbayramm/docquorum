import pytest
from pydantic import BaseModel

from docquorum.llm import FakeClient, Message, StructuredOutputError, generate_structured


class Invoice(BaseModel):
    number: str
    total: float


MESSAGES = [Message(role="user", content="extract")]
VALID = '{"number": "A-1", "total": 12.5}'


@pytest.mark.parametrize("reply", [VALID, f"```json\n{VALID}\n```", f"\n```\n{VALID}\n```\n"])
def test_accepts_plain_and_fenced_json(reply):
    result = generate_structured(FakeClient([reply]), "m", MESSAGES, Invoice)
    assert result.value == Invoice(number="A-1", total=12.5)


def test_invalid_answer_is_repaired_once():
    fake = FakeClient(['{"number": "A-1"}', VALID])

    result = generate_structured(fake, "m", MESSAGES, Invoice)

    assert result.value.total == 12.5
    assert result.calls == 2
    retry = fake.requests[1].messages
    assert retry[-2].content == '{"number": "A-1"}'
    assert "total" in retry[-1].content


def test_gives_up_after_the_allowed_repairs():
    fake = FakeClient(["nope", "still nope"])
    with pytest.raises(StructuredOutputError):
        generate_structured(fake, "m", MESSAGES, Invoice)
    assert len(fake.requests) == 2
