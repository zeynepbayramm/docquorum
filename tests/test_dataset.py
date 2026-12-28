"""Checks that the evaluation labels can be trusted."""

import importlib.util
import json
from collections import Counter
from pathlib import Path

import pytest

from docquorum.ingestion import read_pdf
from docquorum.schemas import SCHEMAS, DocumentType

EVALUATION = Path(__file__).parent.parent / "evaluation"
LABELS = json.loads((EVALUATION / "dataset" / "labels.json").read_text(encoding="utf-8"))
each_label = pytest.mark.parametrize("label", LABELS, ids=lambda label: label["id"])


def test_dataset_composition():
    assert Counter(label["document_type"] for label in LABELS) == {
        "invoice": 20,
        "application_form": 10,
    }
    assert Counter(label["language"] for label in LABELS) == {"tr": 15, "en": 15}
    assert sum(label["challenge"] is not None for label in LABELS) == 10


@each_label
def test_labels_match_the_schema(label):
    schema = SCHEMAS[DocumentType(label["document_type"])]
    parsed = schema.model_validate(label["values"])
    assert parsed.model_dump(mode="json") == label["values"]
    assert set(label["values"]) == set(schema.model_fields) == set(label["printed"])


@each_label
def test_every_labelled_value_is_readable_in_the_pdf(label):
    text = " ".join(read_pdf(EVALUATION / "dataset" / label["file"]).text.split())
    for name, printed in label["printed"].items():
        if printed is not None:
            assert printed in text, name


def test_invoice_totals_add_up_unless_marked():
    for label in LABELS:
        if label["document_type"] == "invoice":
            values = label["values"]
            adds_up = abs(values["subtotal"] + values["tax_amount"] - values["total"]) < 0.005
            assert adds_up == (label["challenge"] != "inconsistent_total"), label["id"]


def test_generator_reproduces_the_committed_labels(tmp_path):
    spec = importlib.util.spec_from_file_location("generator", EVALUATION / "generate_dataset.py")
    generator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(generator)
    assert generator.generate(tmp_path) == LABELS
