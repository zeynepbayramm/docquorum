"""Stand-ins shared by the tests."""

import json
import re

from docquorum.llm import LLMRequest


class FakeEmbedder:
    """Counts words into buckets, so texts that share words are close to each other."""

    name = "fake-embedder"

    def __init__(self) -> None:
        self.calls = 0

    def embed(self, texts: list[str]) -> list[list[float]]:
        self.calls += 1
        vectors = []
        for text in texts:
            vector = [0.01] * 256
            for word in re.findall(r"\w+", text.lower()):
                vector[sum(ord(c) * (i + 1) for i, c in enumerate(word)) % 256] += 1.0
            vectors.append(vector)
        return vectors


INVOICE_ANSWER = {
    "invoice_number": "A-1",
    "issue_date": "2026-04-03",
    "due_date": "2026-05-03",
    "seller_name": "Çınaraltı A.Ş.",
    "seller_tax_id": None,
    "buyer_name": "Güneşli Kafe",
    "currency": "TRY",
    "subtotal": 100.0,
    "tax_amount": 20.0,
    "total": 120.0,
}


def answer_everything(request: LLMRequest) -> str:
    """Plays every agent: fills whichever schema it is asked for."""
    if request.json_schema is None:
        return "A short summary."
    answer = {}
    for name, info in request.json_schema["properties"].items():
        if name in INVOICE_ANSWER:
            answer[name] = INVOICE_ANSWER[name]
        elif name.endswith("_quote"):
            answer[name] = "some words"
        else:
            answer[name] = info.get("type") == "boolean"
    return json.dumps(answer)
