"""Generates the synthetic documents: 30 for the evaluation, 12 for prompt development.

The labels are correct by construction, because the script picks the values first and
prints them into a PDF afterwards. All people, companies and numbers are invented; tax
numbers are deliberately invalid and e-mail addresses use the reserved example.com domain.

Difficulties, which can be combined:
- look_alikes: values that resemble the right one, such as the buyer's tax number next to
  the seller's, or a referee's phone number next to the applicant's
- long: enough invoice lines to push the totals onto another page
- scan_noise: digits read as letters, as in a scan with a poor text layer (2O26, l.25O,5O)
- missing_fields: values left out while their look-alikes stay
- inconsistent_total: a printed total that does not add up

Usage: python evaluation/generate_dataset.py
"""

import json
import random
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

HERE = Path(__file__).parent

# One entry per document. None is an easy document.
INVOICE_PLAN = (
    [None] * 4
    + ["look_alikes"] * 4
    + ["look_alikes+long"] * 3
    + ["look_alikes+scan_noise"] * 3
    + ["look_alikes+missing_fields"] * 3
    + ["look_alikes+scan_noise+long", "look_alikes+inconsistent_total"]
    + ["look_alikes+long+missing_fields"]
)
FORM_PLAN = (
    [None] * 2
    + ["look_alikes"] * 3
    + ["look_alikes+scan_noise"] * 2
    + ["look_alikes+missing_fields"] * 3
)

# Development documents come from another seed, so tuning prompts on them does not leak
# into the evaluation.
DEV_INVOICE_PLAN = [
    None,
    "look_alikes",
    "look_alikes+long",
    "look_alikes+scan_noise",
    "look_alikes+missing_fields",
    "look_alikes+inconsistent_total",
    "look_alikes+scan_noise+long",
    "look_alikes+long+missing_fields",
]
DEV_FORM_PLAN = [
    "look_alikes",
    "look_alikes+scan_noise",
    "look_alikes+missing_fields",
    "look_alikes+missing_fields",
]

SETS = {
    "dataset": (2027, INVOICE_PLAN, FORM_PLAN),
    "dev_dataset": (11, DEV_INVOICE_PLAN, DEV_FORM_PLAN),
}

MONTHS = {
    "tr": "Ocak Şubat Mart Nisan Mayıs Haziran Temmuz Ağustos Eylül Ekim Kasım Aralık".split(),
    "en": (
        "January February March April May June July August September October November December"
    ).split(),
}
SELLERS = {
    "tr": [
        "Kuzey Işık Yazılım Ltd. Şti.",
        "Çınaraltı Kırtasiye A.Ş.",
        "Gümüşdere Lojistik Ltd. Şti.",
        "Öztürkmen Ofis Sistemleri A.Ş.",
        "Şirinköy Gıda San. Tic. Ltd. Şti.",
    ],
    "en": [
        "Harrowgate Print Works Ltd",
        "Bluefinch Analytics GmbH",
        "Northmoor Office Supplies Ltd",
        "Tallow & Reed Studio LLC",
        "Quillbridge Logistics B.V.",
    ],
}
BUYERS = {
    "tr": ["Yıldıztepe Eğitim Kurumları", "Ilgaz Mühendislik A.Ş.", "Güneşli Kafe İşletmesi"],
    "en": ["Fernhill Community College", "Oakline Engineering Ltd", "The Copper Kettle Cafe"],
}
ITEMS = {
    "tr": ["Danışmanlık hizmeti", "Yazıcı kâğıdı", "Bakım paketi", "Ofis sandalyesi", "Kargo"],
    "en": ["Consulting service", "Printer paper", "Maintenance plan", "Office chair", "Shipping"],
}
PEOPLE = {
    "tr": [
        "Elif Çağlayan",
        "Mert Şahinoğlu",
        "İrem Güngörmez",
        "Ozan Kılıçarslan",
        "Duygu Işıkhan",
    ],
    "en": [
        "Clara Whitcombe",
        "Jonas Feldmann",
        "Amelia Rowntree",
        "Lukas Vandermeer",
        "Nora Ashby",
    ],
}
UNIVERSITIES = {
    "tr": ["Akçadere Üniversitesi", "Mavişehir Teknik Üniversitesi", "Kavaklı Üniversitesi"],
    "en": ["Eastvale University", "Marlow Institute of Technology", "Ridgemoor College"],
}
DEPARTMENTS = {
    "tr": ["Bilgisayar Mühendisliği", "İstatistik", "Endüstri Mühendisliği"],
    "en": ["Computer Science", "Statistics", "Industrial Engineering"],
}
POSITIONS = {
    "tr": ["Yapay Zekâ Stajyeri", "Veri Analizi Stajyeri", "Mobil Uygulama Stajyeri"],
    "en": ["Machine Learning Intern", "Data Analysis Intern", "Software Engineering Intern"],
}
# Several wordings per field, so that a system cannot succeed by memorising one label.
LABELS = {
    "tr": {
        "invoice_number": ["Fatura No", "Fatura Numarası", "Belge No"],
        "issue_date": ["Fatura Tarihi", "Düzenleme Tarihi", "Tarih"],
        "due_date": ["Son Ödeme Tarihi", "Vade Tarihi", "Vade"],
        "seller_name": ["Satıcı", "Faturayı Düzenleyen"],
        "seller_tax_id": ["VKN", "Vergi No"],
        "buyer_name": ["Alıcı", "Sayın", "Müşteri"],
        "subtotal": ["Ara Toplam", "KDV Hariç Tutar", "Matrah"],
        "tax_amount": ["KDV (%20)", "Hesaplanan KDV %20"],
        "total": ["Genel Toplam", "Ödenecek Tutar", "KDV Dahil Toplam"],
        "applicant_name": ["Ad Soyad", "Adayın Adı Soyadı"],
        "birth_date": ["Doğum Tarihi"],
        "email": ["E-posta"],
        "phone": ["Telefon", "Cep Telefonu"],
        "university": ["Üniversite", "Öğrenim Gördüğü Kurum"],
        "department": ["Bölüm"],
        "gpa": ["Not Ortalaması (4 üzerinden)", "AGNO (4,00 üzerinden)"],
        "position": ["Başvurulan Pozisyon", "Başvuru Yapılan Program"],
        "start_date": ["Başlangıç Tarihi", "İşe Başlayabileceği Tarih"],
    },
    "en": {
        "invoice_number": ["Invoice No", "Invoice Number", "Invoice #"],
        "issue_date": ["Invoice Date", "Issued On", "Date"],
        "due_date": ["Due Date", "Payment Due", "Pay By"],
        "seller_name": ["From", "Seller"],
        "seller_tax_id": ["Tax ID", "Tax Reg. No"],
        "buyer_name": ["Bill To", "Customer"],
        "subtotal": ["Subtotal", "Net Amount"],
        "tax_amount": ["VAT (20%)", "Tax 20%"],
        "total": ["Total", "Amount Due", "Grand Total"],
        "applicant_name": ["Full Name", "Applicant"],
        "birth_date": ["Date of Birth"],
        "email": ["E-mail"],
        "phone": ["Phone", "Contact Number"],
        "university": ["University", "Home Institution"],
        "department": ["Department", "Field of Study"],
        "gpa": ["GPA (out of 4.00)"],
        "position": ["Position Applied For", "Programme"],
        "start_date": ["Preferred Start Date", "Available From"],
    },
}
FOOTER = {
    "tr": "SENTETİK ÖRNEK - Test amacıyla üretilmiştir, gerçek bir belge değildir.",
    "en": "SYNTHETIC SAMPLE - Generated for testing, not a real document.",
}


@dataclass
class Sample:
    id: str
    document_type: str
    language: str
    challenge: str | None
    values: dict[str, Any] = field(default_factory=dict)
    # The exact text shown in the PDF for each value. Useful for checking evidence.
    printed: dict[str, str | None] = field(default_factory=dict)

    def put(self, name: str, value: Any, printed: str) -> None:
        self.values[name] = value.isoformat() if isinstance(value, date) else value
        self.printed[name] = printed

    def drop(self, *names: str) -> None:
        for name in names:
            self.values[name] = None
            self.printed[name] = None

    def label(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "file": f"pdfs/{self.id}.pdf",
            "document_type": self.document_type,
            "language": self.language,
            "challenge": self.challenge,
            "values": self.values,
            "printed": self.printed,
        }


class Sheet:
    """Draws text from top to bottom on A4 pages."""

    LEFT, RIGHT, MIDDLE = 55, A4[0] - 55, 310

    def __init__(self, path: Path, language: str) -> None:
        self._canvas = Canvas(str(path), pagesize=A4, invariant=1)
        self._language = language
        self.y = A4[1] - 70

    def text(self, content: str, x: float = LEFT, size: int = 10, bold: bool = False) -> None:
        self._canvas.setFont("Body-Bold" if bold else "Body", size)
        self._canvas.drawString(x, self.y, content)

    def right(self, content: str, x: float, bold: bool = False) -> None:
        self._canvas.setFont("Body-Bold" if bold else "Body", 10)
        self._canvas.drawRightString(x, self.y, content)

    def down(self, points: float = 18) -> None:
        self.y -= points

    def rule(self) -> None:
        self._canvas.line(self.LEFT, self.y, self.RIGHT, self.y)
        self.down()

    def heading(self, content: str) -> None:
        self.text(content, size=16, bold=True)
        self.down(32)

    def pair(self, label: str, value: str) -> None:
        self.text(f"{label}:", bold=True)
        width = pdfmetrics.stringWidth(f"{label}:", "Body-Bold", 10)
        self.text(value, x=max(230, self.LEFT + width + 8))
        self.down()

    def paragraph(self, content: str) -> None:
        line = ""
        for word in content.split():
            candidate = f"{line} {word}".strip()
            if pdfmetrics.stringWidth(candidate, "Body", 10) > self.RIGHT - self.LEFT:
                self.text(line)
                self.down(15)
                candidate = word
            line = candidate
        self.text(line)
        self.down(24)

    def new_page(self) -> None:
        self._finish_page()
        self.y = A4[1] - 70

    def save(self) -> None:
        self._finish_page()
        self._canvas.save()

    def _finish_page(self) -> None:
        self._canvas.setFont("Body", 7)
        self._canvas.drawCentredString(A4[0] / 2, 30, FOOTER[self._language])
        self._canvas.showPage()


# --- Formatting -----------------------------------------------------------------------


def show_date(value: date, language: str, style: str) -> str:
    month = MONTHS[language][value.month - 1]
    if style == "words":
        return f"{value.day} {month} {value.year}"
    if style == "iso":
        return value.isoformat()
    # Numeric English dates are ambiguous (3/4 may be March or April), so the label could
    # not be called correct. Abbreviated months avoid that.
    return (
        value.strftime("%d.%m.%Y")
        if language == "tr"
        else (f"{value.day:02d} {month[:3]} {value.year}")
    )


def show_money(amount: float, language: str, currency: str) -> str:
    number = f"{amount:,.2f}"
    if language == "tr":
        number = number.translate(str.maketrans(",.", ".,"))
        return f"{number} {'TL' if currency == 'TRY' else currency}"
    symbol = {"EUR": "€", "GBP": "£", "USD": "$"}[currency]
    return f"{symbol}{number}"


_SCAN_ERRORS = {"0": "O", "1": "l", "5": "S", "8": "B"}


def scan_noise(text: str, rng: random.Random) -> str:
    """Swap one to three digits for the letters that text recognition confuses them with.

    A reader can still tell which digit is meant, so the label stays correct.
    """
    places = [index for index, character in enumerate(text) if character in _SCAN_ERRORS]
    for index in rng.sample(places, min(len(places), rng.randint(1, 3))):
        text = text[:index] + _SCAN_ERRORS[text[index]] + text[index + 1 :]
    return text


def without_accents(text: str) -> str:
    return text.translate(str.maketrans("çğıöşüâÇĞİÖŞÜ", "cgiosuaCGIOSU"))


def invalid_tax_id(rng: random.Random, language: str) -> str:
    """A number of the right shape that cannot belong to a real company."""
    if language == "en":
        return f"00-{rng.randrange(10**6, 10**7)}"  # 00 is not an assigned US prefix
    digits = [rng.randrange(10) for _ in range(9)]
    checksum = 0
    for index, digit in enumerate(digits):
        shifted = (digit + 9 - index) % 10
        part = shifted * 2 ** (9 - index) % 9
        checksum += 9 if shifted and part == 0 else part
    wrong_check_digit = ((10 - checksum % 10) % 10 + 1) % 10
    return "".join(map(str, digits)) + str(wrong_check_digit)


# --- Invoices -------------------------------------------------------------------------


CROWDED_LABELS = {
    # Captions that stay unambiguous next to discounts, part payments and balances.
    "tr": {
        "subtotal": ["KDV Hariç Tutar", "Matrah"],
        "tax_amount": ["Toplam KDV"],
        "total": ["Genel Toplam", "KDV Dahil Toplam"],
    },
    "en": {
        "subtotal": ["Net Amount", "Total before VAT"],
        "tax_amount": ["Total VAT"],
        "total": ["Invoice Total", "Grand Total"],
    },
}


def make_invoice(number: int, challenge: str | None, rng: random.Random, folder: Path) -> Sample:
    language = "tr" if number % 2 else "en"
    tr = language == "tr"
    flags = set((challenge or "").split("+"))
    crowded = "look_alikes" in flags
    sample = Sample(f"invoice_{number:02d}", "invoice", language, challenge)
    currency = "TRY" if tr else rng.choice(["EUR", "GBP", "USD"])
    issued = date(2026, 1, 1) + timedelta(days=rng.randrange(330))
    style = rng.choice(["numeric", "words"])
    due_style = rng.choice(["numeric", "words", "iso"]) if crowded else style

    def noisy(text: str) -> str:
        return scan_noise(text, rng) if "scan_noise" in flags else text

    def money(amount: float) -> str:
        return noisy(show_money(amount, language, currency))

    def day(value: date, how: str) -> str:
        return noisy(show_date(value, language, how))

    count = rng.randint(26, 34) if "long" in flags else rng.randint(5, 9) if crowded else 3
    items = []
    for _ in range(count):
        name = rng.choice(ITEMS[language])
        if crowded:
            name += f" {rng.choice('KLMPRT')}-{rng.randrange(10, 99)}"
        rate = rng.choice([10, 20]) if crowded else 20
        items.append((name, rng.randint(1, 9), rng.randrange(1500, 95000) / 100, rate))
    lines_total = round(sum(quantity * price for _, quantity, price, _ in items), 2)
    discount = round(lines_total * rng.choice([0.05, 0.10]), 2) if crowded else 0.0
    factor = 1 - discount / lines_total
    taxes = {
        rate: round(sum(q * p * r / 100 for _, q, p, r in items if r == rate) * factor, 2)
        for rate in (10, 20)
    }
    subtotal = round(lines_total - discount, 2)
    tax = round(sum(taxes.values()), 2)
    total = round(subtotal + tax, 2)
    if "inconsistent_total" in flags:
        # The label keeps what is printed. Noticing the mismatch is the verifier's job.
        total = round(total + rng.choice([9, 90, 100]), 2)

    due = issued + timedelta(days=rng.choice([14, 30, 45]))
    invoice_number = f"{rng.choice(['FT', 'A', 'INV', 'KS'])}-2026-{rng.randrange(100, 9999):04d}"
    seller, carrier = rng.sample(SELLERS[language], 2)
    buyer = rng.choice(BUYERS[language])
    sample.put("invoice_number", invoice_number, invoice_number)
    sample.put("issue_date", issued, day(issued, style))
    sample.put("due_date", due, day(due, due_style))
    sample.put("seller_name", seller, seller)
    tax_id = invalid_tax_id(rng, language)
    sample.put("seller_tax_id", tax_id, tax_id)
    sample.put("buyer_name", buyer, buyer)
    sample.put("currency", currency, "TL" if tr else show_money(1, language, currency)[0])
    sample.put("subtotal", subtotal, money(subtotal))
    sample.put("tax_amount", tax, money(tax))
    sample.put("total", total, money(total))
    if "missing_fields" in flags:
        sample.drop("due_date", "seller_tax_id", rng.choice(["invoice_number", "issue_date"]))

    options = LABELS[language] | (CROWDED_LABELS[language] if crowded else {})
    labels = {name: rng.choice(choices) for name, choices in options.items()}
    if "scan_noise" in flags:
        labels = {name: without_accents(label) for name, label in labels.items()}

    sheet = Sheet(folder / f"{sample.id}.pdf", language)
    sheet.heading("FATURA" if tr else "INVOICE")
    [_header_as_list, _header_in_columns, _header_as_letter][number % 3](sheet, sample, labels)
    if crowded:
        extras = [
            ("Alıcı VKN" if tr else "Customer Tax ID", invalid_tax_id(rng, language)),
            ("Sipariş No" if tr else "Order No", f"SP-2026-{rng.randrange(1000, 9999)}"),
            ("İrsaliye No" if tr else "Delivery Note", f"IR-2026-{rng.randrange(1000, 9999)}"),
            (
                "Teslim Tarihi" if tr else "Delivery Date",
                day(issued - timedelta(days=rng.randint(2, 9)), style),
            ),
            ("Kargo Firması" if tr else "Carrier", carrier),
        ]
        rng.shuffle(extras)
        for label, value in extras:
            sheet.pair(label, value)

    sheet.down(6)
    sheet.rule()
    columns = ("Açıklama", "Adet", "Birim Fiyat", "Tutar")
    if not tr:
        columns = ("Description", "Qty", "Unit Price", "Amount")
    _item_row(sheet, columns, bold=True)
    for name, quantity, price, _ in items:
        if sheet.y < 80:
            sheet.new_page()
            _item_row(sheet, columns, bold=True)
        _item_row(sheet, (name, str(quantity), money(price), money(round(quantity * price, 2))))
    sheet.rule()
    if sheet.y < 260:
        sheet.new_page()

    rows = [
        (labels[n], sample.printed[n], n == "total") for n in ("subtotal", "tax_amount", "total")
    ]
    if crowded:
        paid = round(total * rng.choice([0.25, 0.4]), 2)
        before = [
            ("Kalemler Toplamı" if tr else "Sum of Lines", money(lines_total), False),
            ("İndirim" if tr else "Discount", money(discount), False),
        ]
        partial = [
            (f"KDV %{rate}" if tr else f"VAT {rate}%", money(amount), False)
            for rate, amount in taxes.items()
        ]
        after = [
            ("Alınan Ön Ödeme" if tr else "Advance Payment", money(paid), False),
            ("Kalan Bakiye" if tr else "Remaining Balance", money(round(total - paid, 2)), False),
        ]
        rows = [*before, rows[0], *partial, *rows[1:], *after]
        earlier = rng.randrange(20000, 900000) / 100
        rows.insert(
            0, ("Önceki Dönem Bakiyesi" if tr else "Previous Balance", money(earlier), False)
        )
    for label, value, bold in rows:
        _total_row(sheet, label, value, bold)
    sheet.save()
    return sample


def _header_as_list(sheet: Sheet, sample: Sample, labels: dict[str, str]) -> None:
    for name in (
        "invoice_number",
        "issue_date",
        "due_date",
        "seller_name",
        "seller_tax_id",
        "buyer_name",
    ):
        if sample.printed[name]:
            sheet.pair(labels[name], sample.printed[name])


def _header_in_columns(sheet: Sheet, sample: Sample, labels: dict[str, str]) -> None:
    # Two blocks side by side: extracted text mixes both columns on the same line.
    def lines(*names: str) -> list[str]:
        return [f"{labels[n]}: {sample.printed[n]}" for n in names if sample.printed[n]]

    left = lines("seller_name", "seller_tax_id", "buyer_name")
    right = lines("invoice_number", "issue_date", "due_date")
    for index in range(max(len(left), len(right))):
        if index < len(left):
            sheet.text(left[index], size=9)
        if index < len(right):
            sheet.text(right[index], x=sheet.MIDDLE, size=9)
        sheet.down()


def _header_as_letter(sheet: Sheet, sample: Sample, labels: dict[str, str]) -> None:
    # The seller appears without any label, and the rest is written as sentences.
    shown = sample.printed
    sheet.text(shown["seller_name"], bold=True)
    sheet.down()
    if shown["seller_tax_id"]:
        sheet.text(f"{labels['seller_tax_id']} {shown['seller_tax_id']}", size=9)
        sheet.down()
    sheet.down(8)
    if sample.language == "tr":
        parts = [f"Sayın {shown['buyer_name']},"]
        if shown["invoice_number"] and shown["issue_date"]:
            parts.append(
                f"{shown['issue_date']} tarihinde düzenlenen {shown['invoice_number']} "
                "numaralı faturanız aşağıdadır."
            )
        elif shown["invoice_number"]:
            parts.append(f"{shown['invoice_number']} numaralı faturanız aşağıdadır.")
        else:
            parts.append(f"{shown['issue_date']} tarihinde düzenlenen faturanız aşağıdadır.")
        if shown["due_date"]:
            parts.append(
                f"Ödemenizi en geç {shown['due_date']} gününe kadar yapmanızı rica ederiz."
            )
    else:
        parts = [f"Dear {shown['buyer_name']},", "please find below your invoice"]
        if shown["invoice_number"]:
            parts[-1] += f" {shown['invoice_number']}"
        if shown["issue_date"]:
            parts[-1] += f", issued on {shown['issue_date']}"
        parts[-1] += "."
        if shown["due_date"]:
            parts.append(f"We kindly ask you to pay no later than {shown['due_date']}.")
    sheet.paragraph(" ".join(parts))


def _item_row(sheet: Sheet, cells: tuple[str, ...], bold: bool = False) -> None:
    sheet.text(cells[0], bold=bold)
    for cell, x in zip(cells[1:], (300, 415, sheet.RIGHT), strict=True):
        sheet.right(cell, x, bold)
    sheet.down()


def _total_row(sheet: Sheet, label: str, value: str, bold: bool = False) -> None:
    sheet.right(label, 415, bold)
    sheet.right(value, sheet.RIGHT, bold)
    sheet.down()


# --- Application forms ----------------------------------------------------------------


def make_form(number: int, challenge: str | None, rng: random.Random, folder: Path) -> Sample:
    language = "tr" if number % 2 else "en"
    tr = language == "tr"
    flags = set((challenge or "").split("+"))
    crowded = "look_alikes" in flags
    sample = Sample(f"form_{number:02d}", "application_form", language, challenge)
    name, referee, contact = rng.sample(PEOPLE[language], 3)
    born = date(2002, 1, 1) + timedelta(days=rng.randrange(1400))
    starts = date(2027, 2, 1) + timedelta(days=rng.randrange(150))
    style = rng.choice(["numeric", "words"])
    start_style = rng.choice(["numeric", "words", "iso"]) if crowded else style
    gpa = rng.randrange(260, 396) / 100

    def noisy(text: str) -> str:
        return scan_noise(text, rng) if "scan_noise" in flags else text

    def day(value: date, how: str) -> str:
        return noisy(show_date(value, language, how))

    def grade(value: float) -> str:
        return noisy(f"{value:.2f}".replace(".", ",") if tr else f"{value:.2f}")

    sample.put("applicant_name", name, name)
    sample.put("birth_date", born, day(born, style))
    email = f"{_ascii(name)}@example.com"
    sample.put("email", email, email)
    phone = _phone(rng, language)
    sample.put("phone", phone, phone)
    university, exchange = rng.sample(UNIVERSITIES[language], 2)
    sample.put("university", university, university)
    department = rng.choice(DEPARTMENTS[language])
    sample.put("department", department, department)
    position, earlier_position = rng.sample(POSITIONS[language], 2)
    sample.put("position", position, position)
    sample.put("gpa", gpa, grade(gpa))
    sample.put("start_date", starts, day(starts, start_style))
    if "missing_fields" in flags:
        sample.drop("phone", "gpa", "birth_date")

    labels = {key: rng.choice(options) for key, options in LABELS[language].items()}
    if "scan_noise" in flags:
        labels = {key: without_accents(label) for key, label in labels.items()}

    def answers(*names: str) -> list[tuple[str, str]]:
        # A form keeps the caption of an unanswered question.
        return [(labels[key], sample.printed[key] or "-") for key in names]

    personal = answers("applicant_name", "birth_date", "email", "phone")
    education = answers("university", "department", "gpa")
    application = answers("position", "start_date")
    sections = [
        ("Kişisel Bilgiler" if tr else "Personal Details", personal),
        ("Eğitim" if tr else "Education", education),
        ("Başvuru" if tr else "Application", application),
    ]
    if crowded:
        filled_in = day(date(2026, 11, 1) + timedelta(days=rng.randrange(50)), style)
        until = day(starts + timedelta(days=rng.choice([90, 120])), start_style)
        personal += [
            ("Acil Durumda Aranacak Kişi" if tr else "Emergency Contact", contact),
            ("Acil Durum Telefonu" if tr else "Emergency Phone", _phone(rng, language)),
        ]
        education[rng.choice([0, 3]) : 0] = [
            ("Değişim Dönemi Üniversitesi" if tr else "Exchange Semester At", exchange),
            (
                "Lise Diploma Notu (100 üzerinden)" if tr else "School Grade (out of 100)",
                grade(rng.randrange(7000, 9900) / 100),
            ),
        ]
        application[rng.choice([0, 2]) : 0] = [
            ("Önceki Staj" if tr else "Previous Internship", earlier_position),
            ("Müsaitlik Bitişi" if tr else "Available Until", until),
            ("Formun Doldurulduğu Tarih" if tr else "Form Completed On", filled_in),
        ]
        # Often the referee comes first, and taking the first name or e-mail is wrong.
        referee_email = f"{_ascii(referee)}@example.com"
        sections.insert(
            rng.choice([0, 3]),
            (
                "Referans" if tr else "Referee",
                [
                    ("Referans Kişi" if tr else "Referee Name", referee),
                    ("Referans E-posta" if tr else "Referee E-mail", referee_email),
                    ("Referans Telefon" if tr else "Referee Phone", _phone(rng, language)),
                ],
            ),
        )
    sheet = Sheet(folder / f"{sample.id}.pdf", language)
    sheet.heading("STAJ BAŞVURU FORMU" if tr else "INTERNSHIP APPLICATION FORM")
    for title, rows in sections:
        sheet.text(title, size=12, bold=True)
        sheet.down(22)
        for label, value in rows:
            sheet.pair(label, value)
        sheet.down(10)
    sheet.save()
    return sample


def _ascii(name: str) -> str:
    table = str.maketrans("çğıöşüâ", "cgiosua")
    return name.replace("İ", "i").replace("I", "ı").lower().translate(table).replace(" ", ".")


def _phone(rng: random.Random, language: str) -> str:
    if language == "tr":
        return f"0500 000 {rng.randrange(100):02d} {rng.randrange(100):02d}"
    return f"020 7946 0{rng.randrange(1000):03d}"  # range reserved for fiction in the UK


# --- Entry point ----------------------------------------------------------------------


def generate(name: str, target: Path) -> list[dict[str, Any]]:
    seed, invoice_plan, form_plan = SETS[name]
    for font, file in (("Body", "DejaVuSans.ttf"), ("Body-Bold", "DejaVuSans-Bold.ttf")):
        pdfmetrics.registerFont(TTFont(font, HERE / "fonts" / file))
    folder = target / "pdfs"
    folder.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    samples = [make_invoice(i, c, rng, folder) for i, c in enumerate(invoice_plan, start=1)]
    samples += [make_form(i, c, rng, folder) for i, c in enumerate(form_plan, start=1)]
    labels = [sample.label() for sample in samples]
    with (target / "labels.json").open("w", encoding="utf-8", newline="\n") as file:
        json.dump(labels, file, ensure_ascii=False, indent=2)
        file.write("\n")
    return labels


LECTURE_NOTES = [
    (
        "Bilgi Erişimi ile Desteklenen Üretim (RAG)",
        [
            "Büyük dil modelleri yalnızca eğitim verisinde gördükleri bilgiyi kullanır. Bu "
            "yüzden güncel olaylar veya kuruma özel belgeler hakkında yanlış ama inandırıcı "
            "cevaplar üretebilirler. Bu duruma halüsinasyon denir.",
            "RAG yönteminde soru önce bir arama adımından geçer. Belgelerde soruyla en ilgili "
            "parçalar bulunur ve modele soruyla birlikte verilir. Model cevabını bu parçalara "
            "dayandırır. Böylece bilgi güncellemek için modeli yeniden eğitmek gerekmez; "
            "belgeleri değiştirmek yeterlidir.",
            "Belgeler aranmadan önce parçalara bölünür. Parça çok büyükse içinde ilgisiz bilgi "
            "kalır, çok küçükse cümlenin bağlamı kaybolur. Komşu parçaların biraz örtüşmesi, "
            "sınırda kalan cümlelerin bölünmesini önler.",
        ],
    ),
    (
        "Gömme Vektörleri ve Değerlendirme",
        [
            "Gömme modeli bir metni sayılardan oluşan bir vektöre dönüştürür. Anlamı yakın "
            "metinlerin vektörleri de birbirine yakındır. Yakınlık çoğunlukla kosinüs "
            "benzerliği ile ölçülür. Vektör veritabanı bu vektörleri saklar ve en yakın "
            "olanları hızla bulur.",
            "Bir RAG sistemi iki ayrı noktada hata yapabilir. Arama adımı doğru parçayı "
            "bulamayabilir ya da model doğru parçayı aldığı hâlde yanlış yorumlayabilir. Bu "
            "nedenle iki adım ayrı ayrı ölçülmelidir.",
            "Cevabın yanında kaynak göstermek, kullanıcının bilgiyi kontrol etmesini sağlar. "
            "Kaynağı olmayan bir cevap doğrulanamaz.",
        ],
    ),
]


def write_examples(target: Path) -> None:
    """One file of each kind for trying out the application."""
    target.mkdir(parents=True, exist_ok=True)
    for source, name in (("invoice_03", "invoice_tr"), ("form_04", "application_form_en")):
        content = (HERE / "dev_dataset" / "pdfs" / f"{source}.pdf").read_bytes()
        (target / f"{name}.pdf").write_bytes(content)
    sheet = Sheet(target / "lecture_notes_tr.pdf", "tr")
    for number, (title, paragraphs) in enumerate(LECTURE_NOTES):
        if number:
            sheet.new_page()
        sheet.heading(title)
        for paragraph in paragraphs:
            sheet.paragraph(paragraph)
    sheet.save()


if __name__ == "__main__":
    for set_name in SETS:
        count = len(generate(set_name, HERE / set_name))
        print(f"Wrote {count} documents to {HERE / set_name}")
    write_examples(HERE.parent / "examples")
