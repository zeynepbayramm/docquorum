"""Tables: one row per document, plus one typed row for its extracted data.

Typed columns, rather than a generic name/value table, let reports be ordinary SQL with
real dates and amounts.
"""

from datetime import UTC, date, datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

Money = Numeric(14, 2, asdecimal=False)


class Base(DeclarativeBase):
    pass


class DocumentRow(Base):
    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String(16), primary_key=True)  # hash of the content
    name: Mapped[str] = mapped_column(String(255))
    document_type: Mapped[str] = mapped_column(String(32), index=True)
    strategy: Mapped[str] = mapped_column(String(32))
    confidence: Mapped[dict[str, float]] = mapped_column(JSON)
    fields_to_review: Mapped[list[str]] = mapped_column(JSON)
    issues: Mapped[list[str]] = mapped_column(JSON)
    summary: Mapped[str | None] = mapped_column(Text)
    text: Mapped[str | None] = mapped_column(Text)
    # Set when a person has checked the values. Corrections keep what was changed, as
    # {field: {"from": ..., "to": ...}}.
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    corrections: Mapped[dict[str, dict[str, str | None]] | None] = mapped_column(JSON)
    processed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )

    invoice: Mapped["InvoiceRow | None"] = relationship(cascade="all, delete-orphan")
    application_form: Mapped["ApplicationFormRow | None"] = relationship(
        cascade="all, delete-orphan"
    )


class InvoiceRow(Base):
    __tablename__ = "invoices"

    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id"), primary_key=True)
    invoice_number: Mapped[str | None] = mapped_column(Text)
    issue_date: Mapped[date | None]
    due_date: Mapped[date | None]
    seller_name: Mapped[str | None] = mapped_column(Text)
    seller_tax_id: Mapped[str | None] = mapped_column(Text)
    buyer_name: Mapped[str | None] = mapped_column(Text)
    currency: Mapped[str | None] = mapped_column(Text)
    subtotal: Mapped[float | None] = mapped_column(Money)
    tax_amount: Mapped[float | None] = mapped_column(Money)
    total: Mapped[float | None] = mapped_column(Money)


class ApplicationFormRow(Base):
    __tablename__ = "application_forms"

    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id"), primary_key=True)
    applicant_name: Mapped[str | None] = mapped_column(Text)
    birth_date: Mapped[date | None]
    email: Mapped[str | None] = mapped_column(Text)
    phone: Mapped[str | None] = mapped_column(Text)
    university: Mapped[str | None] = mapped_column(Text)
    department: Mapped[str | None] = mapped_column(Text)
    gpa: Mapped[float | None] = mapped_column(Numeric(6, 2, asdecimal=False))
    position: Mapped[str | None] = mapped_column(Text)
    start_date: Mapped[date | None]
