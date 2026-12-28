import json
from pathlib import Path

import pytest

from docquorum.agents.evidence import DocumentEvidence
from docquorum.agents.extractor import ExtractionResult
from docquorum.agents.verifier import find_inconsistencies, verify
from docquorum.ingestion import Document, Page, read_document
from docquorum.llm import FakeClient
from docquorum.schemas import DocumentType, Invoice

DEV_SET = Path(__file__).parent.parent / "evaluation" / "dev_dataset"
TEXT = (
    "Satıcı: IŞIK Yazılım A.Ş. Fatura No: A-7\nTarih: 3 Nisan 2026 Vade: 05/04/2026\n"
    "Önceki Bakiye 90,00 TL\nToplam 1.250,50 TL"
)
DOCUMENT = Document(name="x.pdf", pages=[Page(number=1, text=TEXT)])


def extraction(agent: str, **values) -> ExtractionResult:
    return ExtractionResult(
        agent=agent,
        model="m",
        document_type=DocumentType.INVOICE,
        values=dict.fromkeys(Invoice.model_fields) | values,
    )


@pytest.mark.parametrize(
    ("field", "value", "found"),
    [
        ("seller_name", "Işık Yazılım A.Ş.", True),
        ("seller_name", "Işık Donanım", False),
        ("total", 1250.5, True),
        ("total", 250.5, False),  # part of a longer number is not a match
        ("total", 1.25, False),
        ("issue_date", "2026-04-03", True),
        ("due_date", "2026-04-05", True),
        ("due_date", "2026-05-04", True),  # a slash date can be read both ways
        ("issue_date", "2026-04-06", False),
        ("currency", "TRY", True),
        ("currency", "USD", False),
    ],
)
def test_lookup_in_text(field, value, found):
    assert DocumentEvidence(TEXT).contains(field, value) is found


def test_lookup_reads_through_scan_errors():
    evidence = DocumentEvidence(
        "Tarih 2O26-O4-l3 Vade O3.05.2026 Toplam l.25O,S0 TL Kod BOS\nlB May 2O27"
    )
    assert evidence.contains("issue_date", "2026-04-13")
    assert evidence.contains("due_date", "2026-05-03")
    assert evidence.contains("total", 1250.5)
    assert evidence.contains("start_date", "2027-05-18")
    assert not evidence.contains("total", 805.0)


def test_lookup_finds_every_true_label_of_the_development_set():
    for label in json.loads((DEV_SET / "labels.json").read_text(encoding="utf-8")):
        evidence = DocumentEvidence(read_document(DEV_SET / label["file"]).text)
        for name, value in label["values"].items():
            if value is not None:
                assert evidence.contains(name, value), (label["id"], name)


def test_agreement_on_printed_values_needs_no_model():
    fake = FakeClient([])
    results = [extraction(agent, total=1250.5) for agent in "ABC"]

    verification = verify(fake, "m", DOCUMENT, DocumentType.INVOICE, results)

    assert verification.calls == 0
    assert verification.disputed == []
    [candidate] = verification.candidates["total"]
    assert (candidate.agents, candidate.in_text) == (["A", "B", "C"], True)


def test_only_disputed_or_unprinted_values_are_sent_to_the_model():
    fake = FakeClient(['{"total_1": true, "total_2": false, "due_date_1": false}'])
    results = [
        extraction("A", invoice_number="A-7", total=1250.5, due_date="2030-01-01"),
        extraction("B", invoice_number="a-7", total=90.0, due_date="2030-01-01"),
    ]

    verification = verify(fake, "m", DOCUMENT, DocumentType.INVOICE, results)

    assert set(fake.requests[0].json_schema["properties"]) == {"total_1", "total_2", "due_date_1"}
    assert verification.disputed == ["total"]
    assert [option.supported for option in verification.candidates["total"]] == [True, False]
    assert verification.candidates["due_date"][0].in_text is False


def test_failed_agents_abstain_and_a_failed_model_keeps_the_text_lookup():
    failed = extraction("B").model_copy(update={"error": "boom", "values": {}})
    results = [extraction("A", total=90.0), failed, extraction("C", total=1250.5)]

    verification = verify(FakeClient([]), "m", DOCUMENT, DocumentType.INVOICE, results)

    assert verification.error
    assert [option.agents for option in verification.candidates["total"]] == [["A"], ["C"]]
    assert all(option.in_text for option in verification.candidates["total"])


def test_inconsistencies_are_reported():
    values = {"subtotal": 100.0, "tax_amount": 20.0, "total": 129.0}
    values |= {"issue_date": "2026-05-01", "due_date": "2026-04-01"}
    assert len(find_inconsistencies(values)) == 2
    assert find_inconsistencies({"subtotal": 100.0, "tax_amount": 20.0, "total": 120.0}) == []
    assert find_inconsistencies({"subtotal": None, "tax_amount": 20.0, "total": 129.0}) == []
