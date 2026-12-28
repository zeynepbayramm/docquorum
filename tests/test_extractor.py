import json

import pytest

from docquorum.agents.extractor import Extractor, PromptStyle, run_extractors
from docquorum.ingestion import Document, Page
from docquorum.llm import FakeClient
from docquorum.normalize import same_value
from docquorum.schemas import SCHEMAS, DocumentType, Invoice

DOCUMENT = Document(
    name="a.pdf", pages=[Page(number=1, text="Fatura No: A-1\nToplam: 1.250,50 TL")]
)
VALUES = {
    "invoice_number": "A-1",
    "issue_date": "2026-04-03",
    "due_date": None,
    "seller_name": "Çınaraltı A.Ş.",
    "seller_tax_id": "-",
    "buyer_name": "",
    "currency": "TL",
    "subtotal": 1042.08,
    "tax_amount": 208.42,
    "total": 1250.5,
}


def test_direct_extractor_returns_clean_values():
    fake = FakeClient([json.dumps(VALUES)])

    result = Extractor("A", "m", PromptStyle.DIRECT).extract(fake, DOCUMENT, DocumentType.INVOICE)

    assert result.error is None
    assert result.values == VALUES | {"currency": "TRY", "seller_tax_id": None, "buyer_name": None}
    assert result.quotes == {}
    system, user = fake.requests[0].messages
    assert all(name in system.content for name in Invoice.model_fields)
    assert user.content == f"<document>\n{DOCUMENT.text}\n</document>"


def test_evidence_first_asks_for_each_quote_before_its_value():
    answer = {}
    for name, value in VALUES.items():
        answer |= {f"{name}_quote": f"words for {name}", name: value}
    fake = FakeClient([json.dumps(answer)])

    result = Extractor("C", "m", PromptStyle.EVIDENCE_FIRST).extract(
        fake, DOCUMENT, DocumentType.INVOICE
    )

    asked = list(fake.requests[0].json_schema["properties"])
    assert asked[:4] == ["invoice_number_quote", "invoice_number", "issue_date_quote", "issue_date"]
    assert result.values["currency"] == "TRY"
    assert result.quotes["total"] == "words for total"


def test_a_failing_agent_does_not_stop_the_others():
    def reply(request):
        return "not json" if request.model == "broken" else json.dumps(VALUES)

    agents = [
        Extractor("A", "good", PromptStyle.DIRECT),
        Extractor("B", "broken", PromptStyle.DIRECT),
    ]
    [[first, second]] = run_extractors(
        FakeClient(reply), agents, [(DOCUMENT, DocumentType.INVOICE)]
    )

    assert first.values["total"] == 1250.5
    assert second.error and not second.values


def test_documents_are_grouped_by_model():
    fake = FakeClient(lambda _: json.dumps(VALUES))
    agents = [
        Extractor("A", "x", PromptStyle.DIRECT),
        Extractor("B", "y", PromptStyle.DIRECT),
        Extractor("A2", "x", PromptStyle.DIRECT),
    ]

    results = run_extractors(fake, agents, [(DOCUMENT, DocumentType.INVOICE)] * 2)

    assert [request.model for request in fake.requests] == ["x"] * 4 + ["y"] * 2
    assert [[result.agent for result in row] for row in results] == [["A", "B", "A2"]] * 2


@pytest.mark.parametrize("schema", SCHEMAS.values())
def test_every_field_is_required(schema):
    assert set(schema.model_json_schema()["required"]) == set(schema.model_fields)


@pytest.mark.parametrize(
    ("left", "right", "same"),
    [
        ("0500 000 12 34", "05000001234", True),
        ("IŞIK YAZILIM", "Işık Yazılım", True),
        ("Şirket A.Ş.", "Şirket A.Ş", True),
        (12.5, 12.500001, True),
        (12.5, 12.51, False),
        (None, None, True),
        (None, 0.0, False),
        ("A-1", "A-2", False),
    ],
)
def test_same_value(left, right, same):
    assert same_value(left, right) is same
