"""Saving processed documents and running reports. Works on SQLite and PostgreSQL."""

from datetime import date
from pathlib import Path
from typing import Any

from sqlalchemy import Select, create_engine, extract, func, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from docquorum.pipeline import ProcessedDocument
from docquorum.schemas import SCHEMAS, DocumentType
from docquorum.storage.models import ApplicationFormRow, Base, DocumentRow, InvoiceRow

Row = dict[str, Any]


class Database:
    def __init__(self, url: str) -> None:
        location = make_url(url)
        if location.get_backend_name() == "sqlite" and location.database:
            Path(location.database).parent.mkdir(parents=True, exist_ok=True)
        self._engine = create_engine(url)
        Base.metadata.create_all(self._engine)

    def save(self, processed: ProcessedDocument) -> None:
        """Processing the same document again replaces its earlier result."""
        schema = SCHEMAS[processed.document_type]
        data = schema.model_validate(processed.final.values).model_dump()
        row = DocumentRow(
            id=processed.document.id,
            name=processed.document.name,
            document_type=processed.document_type.value,
            strategy=processed.final.strategy.value,
            confidence=processed.final.confidence,
            fields_to_review=processed.fields_to_review,
            issues=processed.issues,
            summary=processed.summary,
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

    def needing_review(self) -> list[Row]:
        rows = self._rows(
            select(
                DocumentRow.name.label("document"),
                DocumentRow.fields_to_review,
                DocumentRow.issues,
            ).order_by(DocumentRow.name)
        )
        return [
            {
                "document": row["document"],
                "uncertain_fields": ", ".join(row["fields_to_review"]),
                "issues": " ".join(row["issues"]),
            }
            for row in rows
            if row["fields_to_review"] or row["issues"]
        ]

    def _rows(self, query: Select) -> list[Row]:
        with self._engine.connect() as connection:
            return [dict(row) for row in connection.execute(query).mappings()]


def _data_columns(table: type[InvoiceRow] | type[ApplicationFormRow]) -> list[Any]:
    return [column for column in table.__table__.columns if column.name != "document_id"]
