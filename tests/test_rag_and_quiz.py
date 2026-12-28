import json

import pytest

from docquorum.education import QuizError, generate_quiz
from docquorum.ingestion import Document, Page
from docquorum.llm import FakeClient
from docquorum.rag import DocumentIndex, ask, split
from tests.fakes import FakeEmbedder

NOTES = Document(
    name="notes.pdf",
    pages=[
        Page(number=1, text="Retrieval finds passages that are close to the question."),
        Page(number=2, text="Bir vektör veritabanı, gömme vektörlerini saklar ve arar."),
    ],
)


def test_chunks_cover_the_page_overlap_and_keep_page_numbers():
    words = " ".join(f"word{i}" for i in range(400))
    document = Document(
        name="long", pages=[Page(number=1, text="short"), Page(number=2, text=words)]
    )

    chunks = split(document, size=300, overlap=60)

    assert chunks[0].text == "short"
    assert {chunk.page for chunk in chunks[1:]} == {2}
    assert all(len(chunk.text) <= 300 for chunk in chunks)
    assert {word for chunk in chunks[1:] for word in chunk.text.split()} == set(words.split())
    for left, right in zip(chunks[1:], chunks[2:], strict=False):
        assert right.text.split()[0] in left.text.split()


@pytest.fixture
def index(tmp_path):
    index = DocumentIndex(tmp_path / "index", FakeEmbedder())
    index.add(NOTES)
    return index


def test_search_finds_the_right_page_and_survives_reopening(index, tmp_path):
    assert index.search("vektör veritabanı nedir", count=1)[0].page == 2
    reopened = DocumentIndex(tmp_path / "index", FakeEmbedder())
    assert reopened.documents() == {NOTES.id: "notes.pdf"}


def test_adding_again_does_not_embed_again(tmp_path):
    embedder = FakeEmbedder()
    index = DocumentIndex(tmp_path / "index", embedder)
    assert index.add(NOTES) == index.add(NOTES) == 2
    assert embedder.calls == 1


def test_search_can_be_limited_and_documents_removed(index):
    other = Document(name="b.pdf", pages=[Page(number=1, text="vektör veritabanı")])
    index.add(other)
    assert {c.document_id for c in index.search("vektör", document_id=NOTES.id)} == {NOTES.id}
    index.remove(NOTES.id)
    assert list(index.documents()) == [other.id]


def reply(found=True, sources=(1,)):
    return json.dumps({"found": found, "answer": "It stores vectors.", "sources": list(sources)})


def test_answer_carries_its_sources(index):
    answer = ask(FakeClient([reply(sources=[1, 1, 9])]), "m", index, "vektör veritabanı")
    assert answer.text == "It stores vectors."
    assert [source.page for source in answer.sources] == [2]


@pytest.mark.parametrize("bad", [reply(found=False), reply(sources=[]), reply(sources=[42])])
def test_unsupported_answers_are_withheld(index, bad):
    assert ask(FakeClient([bad]), "m", index, "anything").text is None


def test_empty_index_needs_no_model(tmp_path):
    empty = DocumentIndex(tmp_path / "empty", FakeEmbedder())
    assert ask(FakeClient([]), "m", empty, "anything").text is None


def choice(quote, wrong=("b", "c", "d")):
    return {
        "question": "What does it store?",
        "correct_option": "Vectors",
        "wrong_options": list(wrong),
        "explanation": "The notes say so.",
        "quote": quote,
    }


def test_quiz_keeps_only_questions_with_a_real_quote():
    draft = {
        "multiple_choice": [
            choice("bir vektör veritabanı, gömme vektörlerini saklar"),
            choice("This sentence is not in the notes at all."),
            choice("Retrieval finds passages", wrong=("vectors", "c", "d")),
        ],
        "open_questions": [
            {
                "question": "Why?",
                "answer": "So.",
                "quote": "Retrieval finds passages that are close",
            }
        ],
    }

    quiz = generate_quiz(FakeClient([json.dumps(draft)]), "m", NOTES)

    [question] = quiz.multiple_choice
    assert question.options[question.correct] == "Vectors"
    assert question.page == 2
    assert quiz.open_questions[0].page == 1
    assert quiz.dropped == 2


def test_quiz_without_any_supported_question_is_an_error():
    draft = {"multiple_choice": [choice("made up sentence here")], "open_questions": []}
    with pytest.raises(QuizError):
        generate_quiz(FakeClient([json.dumps(draft)]), "m", NOTES)


def test_long_notes_are_sampled_from_the_whole_document():
    long = Document(
        name="long", pages=[Page(number=i, text=f"page {i} " + "x" * 3000) for i in range(1, 13)]
    )
    draft = {
        "multiple_choice": [],
        "open_questions": [{"question": "?", "answer": "!", "quote": "page 1 xxxxxxxxxxxxxxxxxxx"}],
    }
    quiz = generate_quiz(FakeClient([json.dumps(draft)]), "m", long)
    assert quiz.pages_used == [1, 5, 9]
