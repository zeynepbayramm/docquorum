"""Saving processed documents and running reports. Works on SQLite and PostgreSQL."""

from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel
from sqlalchemy import Select, create_engine, extract, func, inspect, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from docquorum.pipeline import ProcessedDocument
from docquorum.schemas import SCHEMAS, DocumentType
from docquorum.storage.models import ApplicationFormRow, Base, DocumentRow, InvoiceRow

Row = dict[str, Any]


class StoredDocument(BaseModel):
    """A saved document as the review screen needs it."""

    id: str
    name: str
    document_type: DocumentType
    values: dict[str, Any]
    text: str | None
    fields_to_review: list[str]
    issues: list[str]
    reviewed: bool


class Database:
    def __init__(self, url: str) -> None:
        location = make_url(url)
        if location.get_backend_name() == "sqlite" and location.database:
            Path(location.database).parent.mkdir(parents=True, exist_ok=True)
        self._engine = create_engine(url)
        Base.metadata.create_all(self._engine)
        self._add_new_columns()

    def save(self, processed: ProcessedDocument) -> None:
        """Processing the same document again replaces its earlier result."""
        schema = SCHEMAS[processed.document_type]
        data = schema.model_validate(processed.final.values).model_dump()
        row = DocumentRow(
            id=processed.document.id,
            name=processed.document.name,
            document_type=processed.document_type.value,
            strategy=processed.method,
            confidence=processed.final.confidence,
            fields_to_review=processed.fields_to_review,
            issues=processed.issues,
            summary=processed.summary,
            text=processed.document.text,
        )
        if processed.document_type is DocumentType.INVOICE:
            row.invoice = InvoiceRow(**data)
        else:
            row.application_form = ApplicationFormRow(**data)
        with Session(self._engine) as session, session.begin():
            earlier = session.get(DocumentRow, row.id)
            if earlier:
                session.delete(earlier)
                session.flush()
            session.add(row)

    def waiting_for_review(self) -> list[Row]:
        """Documents with uncertain fields or issues that nobody has approved yet."""
        rows = self._rows(
            select(
                DocumentRow.id,
                DocumentRow.name,
                DocumentRow.fields_to_review,
                DocumentRow.issues,
            )
            .where(DocumentRow.reviewed_at.is_(None))
            .order_by(DocumentRow.processed_at)
        )
        return [row for row in rows if row["fields_to_review"] or row["issues"]]

    def load(self, document_id: str) -> StoredDocument | None:
        with Session(self._engine) as session:
            row = session.get(DocumentRow, document_id)
            if row is None:
                return None
            kind = DocumentType(row.document_type)
            return StoredDocument(
                id=row.id,
                name=row.name,
                document_type=kind,
                values={name: getattr(_data(row), name) for name in SCHEMAS[kind].model_fields},
                text=row.text,
                fields_to_review=row.fields_to_review,
                issues=row.issues,
                reviewed=row.reviewed_at is not None,
            )

    def approve(self, document_id: str, values: dict[str, Any]) -> int:
        """Store the checked values, remember what changed, return the number of changes.

        Raises pydantic.ValidationError if a value does not fit its field.
        """
        with Session(self._engine) as session, session.begin():
            row = session.get_one(DocumentRow, document_id)
            checked = SCHEMAS[DocumentType(row.document_type)].model_validate(values).model_dump()
            data = _data(row)
            corrections = dict(row.corrections or {})
            changes = 0
            for name, value in checked.items():
                old = getattr(data, name)
                if old == value:
                    continue
                changes += 1
                first = corrections.get(name, {"from": _as_text(old)})
                corrections[name] = first | {"to": _as_text(value)}
                setattr(data, name, value)
            row.corrections = corrections
            row.reviewed_at = datetime.now(UTC)
        return changes

    def delete(self, document_id: str) -> None:
        with Session(self._engine) as session, session.begin():
            row = session.get(DocumentRow, document_id)
            if row:
                session.delete(row)

    def invoices(self) -> list[Row]:
        return self._rows(
            select(DocumentRow.name.label("document"), *_data_columns(InvoiceRow))
            .join(InvoiceRow)
            .order_by(InvoiceRow.issue_date.desc())
        )

    def application_forms(self) -> list[Row]:
        return self._rows(
            select(DocumentRow.name.label("document"), *_data_columns(ApplicationFormRow))
            .join(ApplicationFormRow)
            .order_by(ApplicationFormRow.applicant_name)
        )

    def monthly_totals(self) -> list[Row]:
        """Currencies stay separate: adding them up would need exchange rates."""
        year = extract("year", InvoiceRow.issue_date)
        month = extract("month", InvoiceRow.issue_date)
        return self._rows(
            select(
                year.label("year"),
                month.label("month"),
                InvoiceRow.currency,
                func.count().label("invoices"),
                func.sum(InvoiceRow.tax_amount).label("tax"),
                func.sum(InvoiceRow.total).label("total"),
            )
            .where(InvoiceRow.issue_date.is_not(None), InvoiceRow.total.is_not(None))
            .group_by(year, month, InvoiceRow.currency)
            .order_by(year, month, InvoiceRow.currency)
        )

    def due_after(self, day: date) -> list[Row]:
        return self._rows(
            select(
                InvoiceRow.due_date,
                InvoiceRow.seller_name,
                InvoiceRow.invoice_number,
                InvoiceRow.total,
                InvoiceRow.currency,
            )
            .where(InvoiceRow.due_date >= day)
            .order_by(InvoiceRow.due_date)
        )

    def corrections(self) -> list[Row]:
        """Every value a person changed. This shows where the models are weak."""
        rows = self._rows(
            select(DocumentRow.name, DocumentRow.corrections)
            .where(DocumentRow.reviewed_at.is_not(None))
            .order_by(DocumentRow.reviewed_at.desc())
        )
        return [
            {"document": row["name"], "field": field, "from": change["from"], "to": change["to"]}
            for row in rows
            for field, change in (row["corrections"] or {}).items()
        ]

    def _add_new_columns(self) -> None:
        """Bring a database from an earlier version up to date.

        create_all() adds missing tables but not missing columns. All later additions are
        nullable, so adding them is enough and existing rows stay as they are.
        """
        present = {column["name"] for column in inspect(self._engine).get_columns("documents")}
        with self._engine.begin() as connection:
            for column in DocumentRow.__table__.columns:
                if column.name not in present:
                    kind = column.type.compile(self._engine.dialect)
                    connection.execute(
                        text(f'ALTER TABLE documents ADD COLUMN "{column.name}" {kind}')
                    )

    def _rows(self, query: Select) -> list[Row]:
        with self._engine.connect() as connection:
            return [dict(row) for row in connection.execute(query).mappings()]


def _data_columns(table: type[InvoiceRow] | type[ApplicationFormRow]) -> list[Any]:
    return [column for column in table.__table__.columns if column.name != "document_id"]


def _as_text(value: Any) -> str | None:
    if value is None:
        return None
    return f"{value:.2f}" if isinstance(value, int | float) else str(value)


def _data(row: DocumentRow) -> InvoiceRow | ApplicationFormRow:
    data = row.invoice or row.application_form
    assert data is not None  # every document is saved together with its data
    return data
