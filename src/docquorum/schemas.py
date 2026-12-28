"""What the agents extract from each document type.

Every field is required but nullable. The model must therefore say "not in the document"
explicitly, which lets the evaluation tell an honest null apart from an invented value.
"""

from datetime import date
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field, field_validator

_EMPTY_ANSWERS = {"", "-", "n/a", "null", "none"}
_CURRENCY_CODES = {"TL": "TRY", "₺": "TRY", "€": "EUR", "£": "GBP", "$": "USD"}


class DocumentType(StrEnum):
    INVOICE = "invoice"
    APPLICATION_FORM = "application_form"


class Extraction(BaseModel):
    """Base class: treats the usual ways of writing "nothing" as null."""

    @field_validator("*", mode="before")
    @classmethod
    def _empty_means_null(cls, value: Any) -> Any:
        if isinstance(value, str) and value.strip().lower() in _EMPTY_ANSWERS:
            return None
        return value


class Invoice(Extraction):
    invoice_number: str | None = Field(description="Number of this invoice, not of an order")
    issue_date: date | None = Field(description="Date the invoice was issued, YYYY-MM-DD")
    due_date: date | None = Field(description="Last payment date, YYYY-MM-DD")
    seller_name: str | None = Field(description="Company that issued the invoice")
    seller_tax_id: str | None = Field(description="Tax number of the seller")
    buyer_name: str | None = Field(description="Customer who has to pay")
    currency: str | None = Field(
        description="ISO 4217 code such as TRY, EUR, GBP or USD, also when only a symbol is shown"
    )
    subtotal: float | None = Field(description="Net amount: after discounts, before tax")
    tax_amount: float | None = Field(description="VAT or KDV amount")
    total: float | None = Field(description="Total of this invoice including tax, as printed")

    @field_validator("currency")
    @classmethod
    def _use_iso_code(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip().upper()
        return _CURRENCY_CODES.get(value, value)


class ApplicationForm(Extraction):
    applicant_name: str | None = Field(description="Full name of the applicant")
    birth_date: date | None = Field(description="Birth date of the applicant, YYYY-MM-DD")
    email: str | None = Field(description="E-mail address of the applicant")
    phone: str | None = Field(description="Phone number of the applicant")
    university: str | None = Field(description="Home university, not one visited on an exchange")
    department: str | None = Field(description="Department or field of study")
    gpa: float | None = Field(description="Grade point average, without the scale")
    position: str | None = Field(description="Position or programme applied for")
    start_date: date | None = Field(description="Requested start date, YYYY-MM-DD")


SCHEMAS: dict[DocumentType, type[Extraction]] = {
    DocumentType.INVOICE: Invoice,
    DocumentType.APPLICATION_FORM: ApplicationForm,
}
