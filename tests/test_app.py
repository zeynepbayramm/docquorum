"""Clicks through the interface with a fake model."""

import json
from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

import docquorum.llm
import docquorum.rag
from docquorum.llm import FakeClient, LLMError
from tests.fakes import FakeEmbedder, answer_everything

APP = str(Path(__file__).parent.parent / "app" / "main.py")
QUOTE = "Gömme modeli bir metni sayılardan oluşan bir vektöre dönüştürür."


def reply(request):
    fields = (request.json_schema or {}).get("properties", {})
    if "found" in fields:
        return json.dumps({"found": True, "answer": "Benzerlik ölçülür.", "sources": [1]})
    if "multiple_choice" in fields:
        item = {
            "question": "Gömme modeli ne yapar?",
            "correct_option": "Metni vektöre dönüştürür",
            "wrong_options": ["Belge siler", "Ses üretir", "Resim çizer"],
            "explanation": "Notlarda yazıyor.",
            "quote": QUOTE,
        }
        return json.dumps({"multiple_choice": [item], "open_questions": []})
    return answer_everything(request)


@pytest.fixture
def start(monkeypatch, tmp_path):
    monkeypatch.setenv("DOCQUORUM_DATABASE_URL", f"sqlite:///{(tmp_path / 'a.db').as_posix()}")
    monkeypatch.setenv("DOCQUORUM_INDEX_PATH", str(tmp_path / "index"))
    monkeypatch.setattr(docquorum.rag, "LiteLLMEmbedder", lambda settings: FakeEmbedder())

    def launch(answer=reply) -> AppTest:
        monkeypatch.setattr(docquorum.llm, "build_client", lambda settings: FakeClient(answer))
        st.cache_resource.clear()
        app = AppTest.from_file(APP, default_timeout=60).run()
        assert not app.exception
        return app

    yield launch
    st.cache_resource.clear()


def click(app: AppTest, label: str) -> AppTest:
    next(button for button in app.button if button.label == label).click()
    app.run()
    assert not app.exception
    return app


def texts(elements) -> str:
    return " ".join(str(element.value) for element in elements)


def test_extracting_fills_the_reports(start):
    app = start()
    assert "No invoices yet." in texts(app.info)

    app.checkbox(key="extract_invoice_example").check().run()
    click(app, "Extract data")

    assert "A short summary." in texts(app.markdown)
    assert "No invoices yet." not in texts(app.info)


def test_three_agents_and_a_broken_verifier_are_reported(start):
    def disagree(request):
        fields = (request.json_schema or {}).get("properties", {})
        if fields and "total_1" in fields:
            raise LLMError("process has terminated")
        text = answer_everything(request)
        return text.replace("120.0", "121.0") if "gemma" in request.model else text

    app = start(disagree)
    app.checkbox(key="extract_invoice_example").check().run()
    next(r for r in app.radio if r.label == "Reading mode").set_value(False).run()
    click(app, "Extract data")

    assert "verifier model stopped working" in texts(app.warning)


def test_reviewing_a_document(start):
    app = start()
    assert "Nothing is waiting for review." in texts(app.info)
    app.checkbox(key="extract_invoice_example").check().run()
    click(app, "Extract data")
    app.run()

    next(box for box in app.text_input if box.label.startswith("Seller tax ID")).set_value("77")
    click(app, "Approve")

    assert "approved, 1 corrected" in texts(app.success)
    assert "Nothing is waiting for review." in texts(app.info)


def test_asking_shows_the_source(start):
    app = start()
    app.checkbox(key="ask_example").check().run()
    click(app, "Add to the library")
    next(b for b in app.text_input if b.label == "Your question").set_value(
        "Gömme modeli ne yapar?"
    )
    click(app, "Ask")

    assert "Benzerlik ölçülür." in texts(app.markdown)
    assert any("lecture_notes_tr.pdf, page" in item.label for item in app.expander)


def test_quiz_is_graded(start):
    app = start()
    app.checkbox(key="study_example").check().run()
    click(app, "Create quiz")
    question = app.radio(key="quiz_1_1")
    question.set_value(question.options.index("Metni vektöre dönüştürür"))
    click(app, "Check answers")

    assert "1 of 1" in texts(app.subheader)


def test_a_stopped_model_gives_a_readable_message(start):
    def down(request):
        raise LLMError("connection refused")

    app = start(down)
    app.checkbox(key="extract_invoice_example").check().run()
    click(app, "Extract data")

    assert "Is Ollama running" in texts(app.error)
