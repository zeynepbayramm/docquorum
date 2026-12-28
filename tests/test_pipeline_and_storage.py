import os
import sqlite3
from datetime import date

import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine

from docquorum.config import Settings
from docquorum.ingestion import Document, Page
from docquorum.llm import FakeClient, LLMError
from docquorum.pipeline import PipelineError, process
from docquorum.schemas import DocumentType
from docquorum.storage import Database
from docquorum.storage.models import Base
from tests.fakes import INVOICE_ANSWER, answer_everything

SETTINGS = Settings(_env_file=None)


def invoice(name: str = "a.pdf", extra: str = "") -> Document:
    text = (
        "Çınaraltı A.Ş. Fatura No A-1 Tarih 03.04.2026 Vade 03.05.2026 Güneşli Kafe "
        f"Ara Toplam 100,00 TL KDV 20,00 TL Toplam 120,00 TL {extra}"
    )
    return Document(name=name, pages=[Page(number=1, text=text)])


def run(document: Document, reply=answer_everything):
    return process(FakeClient(reply), SETTINGS, document, DocumentType.INVOICE)


def test_pipeline_end_to_end():
    result = run(invoice())

    assert result.final.values == INVOICE_ANSWER
    assert result.verification.calls == 0
    assert (result.issues, result.summary) == ([], "A short summary.")
    assert result.fields_to_review == ["seller_tax_id"]


def test_single_agent_mode_uses_one_model_and_flags_unprinted_values():
    def reply(request):
        return answer_everything(request).replace("A-1", "Z-9")

    client = FakeClient(reply)
    result = process(client, SETTINGS, invoice(), DocumentType.INVOICE, single_agent=True)

    assert {request.model for request in client.requests} == {SETTINGS.extractor_a_model}
    assert result.method == "single"
    assert result.final.values["total"] == 120.0
    assert "invoice_number" in result.fields_to_review
    assert "total" not in result.fields_to_review


def test_a_document_of_the_wrong_type_is_reported():
    def nothing_found(request):
        if request.json_schema is None:
            return "A cover letter."
        names = request.json_schema["properties"]
        return "{" + ", ".join(f'"{name}": null' for name in names) + "}"

    [issue] = run(invoice(), nothing_found).issues
    assert "really an invoice" in issue


def test_pipeline_survives_a_failing_summary_but_not_failing_extractors():
    def no_summary(request):
        if request.json_schema is None:
            raise LLMError("down")
        return answer_everything(request)

    assert run(invoice(), no_summary).summary is None
    with pytest.raises(PipelineError):
        process(FakeClient([]), SETTINGS, invoice(), DocumentType.INVOICE)


@pytest.fixture
def database(tmp_path):
    """SQLite by default. CI also runs these tests on PostgreSQL through this variable."""
    url = os.environ.get("DOCQUORUM_TEST_DATABASE_URL")
    if url:
        engine = create_engine(url)
        Base.metadata.drop_all(engine)
        engine.dispose()
    return Database(url or f"sqlite:///{(tmp_path / 'new' / 'test.sqlite').as_posix()}")


def test_saving_twice_keeps_one_row(database):
    database.save(run(invoice("first name.pdf")))
    database.save(run(invoice("renamed.pdf")))

    [row] = database.invoices()
    assert row["document"] == "renamed.pdf"
    assert row["issue_date"] == date(2026, 4, 3)
    assert row["total"] == 120.0


def test_reports(database):
    def in_euros(request):
        return answer_everything(request).replace("TRY", "EUR").replace("120.0", "129.0")

    database.save(run(invoice("one.pdf")))
    database.save(run(invoice("two.pdf", extra="second")))
    database.save(run(invoice("three.pdf", extra="€ 129,00"), in_euros))

    totals = {
        (r["month"], r["currency"]): (r["invoices"], r["total"]) for r in database.monthly_totals()
    }
    assert totals == {(4, "TRY"): (2, 240.0), (4, "EUR"): (1, 129.0)}
    assert len(database.due_after(date(2026, 5, 3))) == 3
    assert database.due_after(date(2026, 5, 4)) == []
    review = {row["name"]: row["issues"] for row in database.waiting_for_review()}
    assert "120.00, not 129.00" in review["three.pdf"][0]


def test_delete_removes_the_data_too(database):
    document = invoice()
    database.save(run(document))
    database.delete(document.id)
    assert database.invoices() == []
    database.save(run(document))
    assert len(database.invoices()) == 1


def test_review_stores_corrections_and_empties_the_queue(database):
    document = invoice()
    database.save(run(document))
    assert [row["id"] for row in database.waiting_for_review()] == [document.id]

    stored = database.load(document.id)
    assert stored.text == document.text
    checked = stored.values | {"total": 125.0, "seller_tax_id": "77"}
    assert database.approve(document.id, checked) == 2

    assert database.waiting_for_review() == []
    assert database.load(document.id).values["total"] == 125.0
    changes = {row["field"]: (row["from"], row["to"]) for row in database.corrections()}
    assert changes == {"total": ("120.00", "125.00"), "seller_tax_id": (None, "77")}


def test_a_second_correction_keeps_the_original_value(database):
    document = invoice()
    database.save(run(document))
    for total in (125.0, 126.0):
        database.approve(document.id, database.load(document.id).values | {"total": total})
    [change] = database.corrections()
    assert (change["from"], change["to"]) == ("120.00", "126.00")


def test_invalid_corrections_are_refused(database):
    document = invoice()
    database.save(run(document))
    with pytest.raises(ValidationError):
        database.approve(document.id, database.load(document.id).values | {"total": "lots"})
    assert database.waiting_for_review()


def test_a_database_from_version_1_0_is_upgraded(tmp_path):
    path = tmp_path / "old.sqlite"
    old = sqlite3.connect(path)
    old.execute(
        "CREATE TABLE documents (id VARCHAR(16) PRIMARY KEY, name VARCHAR(255), "
        "document_type VARCHAR(32), strategy VARCHAR(32), confidence JSON, "
        "fields_to_review JSON, issues JSON, summary TEXT, processed_at DATETIME)"
    )
    old.execute(
        "INSERT INTO documents VALUES ('a', 'old.pdf', 'invoice', 'single', '{}', "
        "'[\"total\"]', '[]', NULL, '2026-12-28 10:00:00')"
    )
    old.commit()
    old.close()

    for _ in range(2):  # a second start changes nothing
        upgraded = Database(f"sqlite:///{path.as_posix()}")
        assert [row["name"] for row in upgraded.waiting_for_review()] == ["old.pdf"]


def test_values_text_recognition_was_unsure_about_are_reviewed():
    page = invoice().pages[0]
    clear = page.text.replace("120,00", "?")
    scan = Document(name="scan.pdf", pages=[page.model_copy(update={"clear_text": clear})])

    result = run(scan)

    assert result.final.values["total"] == 120.0
    assert "total" in result.fields_to_review
    assert "subtotal" not in result.fields_to_review


def test_invented_numbers_in_the_summary_are_reported():
    def reply(request):
        if request.json_schema is None:
            return "Invoice A-1 of 3 April 2026 over 120.00 TL, or 999.99 TL, due 1 May 2027."
        return answer_everything(request)

    assert run(invoice(), reply).summary_doubts == ["2027-05-01", "999.99"]
