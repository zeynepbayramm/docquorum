"""The DocQuorum web interface. Start with: streamlit run app/main.py"""

from datetime import date
from pathlib import Path
from typing import Any

import streamlit as st

import docquorum.llm as llm
import docquorum.rag as rag
from docquorum.aggregation import Strategy
from docquorum.config import Settings
from docquorum.education import Quiz, QuizError, generate_quiz
from docquorum.ingestion import Document, DocumentError, read_pdf, read_pdf_bytes
from docquorum.pipeline import PipelineError, ProcessedDocument, process
from docquorum.schemas import DocumentType
from docquorum.storage import Database

EXAMPLES = Path(__file__).parent.parent / "examples"
STRATEGIES = {
    Strategy.WEIGHTED: "Evidence-weighted",
    Strategy.MAJORITY: "Majority vote",
    Strategy.JUDGE: "Judge model",
}
STRATEGY_HELP = (
    "Evidence-weighted: answers backed by the text count more. "
    "Majority vote: the most common answer wins. "
    "Judge model: another model settles disagreements."
)
TYPE_NAMES = {
    DocumentType.INVOICE: "Invoice",
    DocumentType.APPLICATION_FORM: "Application form",
}


@st.cache_resource
def services() -> tuple[Settings, llm.LLMClient, Database, rag.DocumentIndex]:
    settings = Settings()
    index = rag.DocumentIndex(settings.index_path, rag.LiteLLMEmbedder(settings))
    return settings, llm.build_client(settings), Database(settings.database_url), index


def choose_document(key: str, example: str) -> Document | None:
    """Upload a PDF, or use the bundled example."""
    upload = st.file_uploader("PDF file", type="pdf", key=f"{key}_upload")
    use_example = st.checkbox(f"Use the example file {example}", key=f"{key}_example")
    try:
        if upload:
            return read_pdf_bytes(upload.getvalue(), upload.name)
        if use_example:
            return read_pdf(EXAMPLES / example)
    except DocumentError as error:
        st.error(str(error))
    return None


def explain_failure(error: Exception) -> None:
    st.error("The model could not finish this step. Is Ollama running, and is the model installed?")
    st.caption(str(error)[:500])


def table(rows: list[dict[str, Any]], empty: str) -> None:
    if rows:
        st.dataframe(rows, hide_index=True, width="stretch")
    else:
        st.info(empty)


# --- Extract --------------------------------------------------------------------------


def extract_tab() -> None:
    settings, client, database, _ = services()
    kind = st.radio(
        "Document type", list(DocumentType), format_func=TYPE_NAMES.get, horizontal=True
    )
    example = "invoice_tr.pdf" if kind is DocumentType.INVOICE else "application_form_en.pdf"
    document = choose_document(f"extract_{kind.value}", example)
    single = st.radio(
        "Reading mode",
        [True, False],
        format_func={True: "Quick: one agent", False: "Thorough: three agents"}.get,
        help=(
            "In our evaluation, one agent was as accurate as three. Three agents show you "
            "where models disagree, but switching models can take a few minutes."
        ),
        horizontal=True,
    )
    left, right = st.columns(2)
    strategy = left.selectbox(
        "How to combine the agents",
        list(STRATEGIES),
        format_func=STRATEGIES.get,
        help=STRATEGY_HELP,
        disabled=single,
    )
    language = right.selectbox("Summary language", ["English", "Turkish"])
    if st.button("Extract data", type="primary", disabled=document is None):
        try:
            waiting = (
                "Reading the document. The first run loads the model and takes longer..."
                if single
                else "Three agents are reading the document. This can take a few minutes..."
            )
            with st.spinner(waiting, show_time=True):
                result = process(client, settings, document, kind, strategy, language, single)
            database.save(result)
            st.session_state.result = result
        except (PipelineError, llm.LLMError) as error:
            st.session_state.pop("result", None)
            explain_failure(error)
    if "result" in st.session_state:
        show_result(st.session_state.result)


def show_result(result: ProcessedDocument) -> None:
    st.subheader(result.document.name)
    if result.summary:
        st.write(result.summary)
    for issue in result.issues:
        st.warning(issue)
    for step in result.model_failures:
        st.warning(
            f"The {step} model stopped working, so its opinion is missing from this result. "
            "Please check the values the agents disagree on."
        )
    if result.fields_to_review:
        st.info("Please check: " + ", ".join(map(readable, result.fields_to_review)))
    table(
        [
            {
                "Field": readable(name),
                "Value": shown(value),
                "Confidence": f"{result.final.confidence[name]:.0%}",
            }
            for name, value in result.final.values.items()
        ],
        "Nothing was extracted.",
    )
    with st.expander("What each agent answered"):
        for extraction in result.extractions:
            if extraction.error:
                st.caption(f"Agent {extraction.agent} failed: {extraction.error[:300]}")
        table(
            [
                {
                    "Field": readable(name),
                    "Answer": shown(option.value),
                    "Agents": ", ".join(option.agents),
                    "Printed in document": {True: "yes", False: "no"}.get(option.in_text, "-"),
                    "Verifier": {True: "supports", False: "rejects"}.get(option.supported, "-"),
                }
                for name, options in result.verification.candidates.items()
                for option in options
            ],
            "No agent answered.",
        )


def readable(name: str) -> str:
    return name.replace("_", " ").capitalize().replace("Gpa", "GPA").replace(" id", " ID")


def shown(value: Any) -> str:
    if value is None:
        return "not in the document"
    return f"{value:,.2f}" if isinstance(value, float) else str(value)


# --- Ask ------------------------------------------------------------------------------


def ask_tab() -> None:
    settings, client, _, index = services()
    document = choose_document("ask", "lecture_notes_tr.pdf")
    if st.button("Add to the library", disabled=document is None):
        try:
            with st.spinner("Indexing..."):
                count = index.add(document)
            st.success(f"{document.name} is searchable ({count} passages).")
        except llm.LLMError as error:
            explain_failure(error)

    library = index.documents()
    if not library:
        st.info("Add a document to the library to ask questions about it.")
        return
    scope = st.selectbox(
        "Search in",
        [None, *library],
        format_func=lambda key: "All documents" if key is None else library[key],
    )
    with st.form("question", border=False):
        question = st.text_input("Your question")
        asked = st.form_submit_button("Ask", type="primary")
    if asked and question.strip():
        try:
            with st.spinner("Searching the documents..."):
                answer = rag.ask(client, settings.assistant_model, index, question, scope)
        except llm.LLMError as error:
            explain_failure(error)
            return
        if answer.text is None:
            st.warning("The documents do not seem to answer this question.")
            return
        st.write(answer.text)
        for source in answer.sources:
            with st.expander(f"Source: {source.document_name}, page {source.page}"):
                st.text(source.text)


# --- Study ----------------------------------------------------------------------------


def study_tab() -> None:
    settings, client, _, _ = services()
    notes = choose_document("study", "lecture_notes_tr.pdf")
    left, right = st.columns(2)
    choices = left.slider("Multiple-choice questions", 1, 10, 5)
    open_questions = right.slider("Open questions", 0, 5, 2)
    if st.button("Create quiz", type="primary", disabled=notes is None):
        try:
            with st.spinner("Writing questions..."):
                quiz = generate_quiz(
                    client, settings.assistant_model, notes, choices, open_questions
                )
            st.session_state.quiz = quiz
            st.session_state.quiz_number = st.session_state.get("quiz_number", 0) + 1
            st.session_state.checked = False
        except (QuizError, llm.LLMError) as error:
            explain_failure(error)
    if "quiz" in st.session_state:
        show_quiz(st.session_state.quiz, st.session_state.quiz_number)


def show_quiz(quiz: Quiz, number: int) -> None:
    if quiz.dropped:
        st.caption(f"{quiz.dropped} question(s) removed because the notes did not support them.")
    with st.form(f"quiz_{number}"):
        picks = [
            st.radio(
                f"{i}. {item.question}",
                range(len(item.options)),
                format_func=item.options.__getitem__,
                index=None,
                key=f"quiz_{number}_{i}",
            )
            for i, item in enumerate(quiz.multiple_choice, start=1)
        ]
        for i, item in enumerate(quiz.open_questions, start=len(picks) + 1):
            st.text_area(f"{i}. {item.question}", key=f"quiz_{number}_{i}")
        if st.form_submit_button("Check answers"):
            st.session_state.checked = True
    if not st.session_state.checked:
        return
    if picks:
        right = sum(
            pick == item.correct for pick, item in zip(picks, quiz.multiple_choice, strict=True)
        )
        st.subheader(f"{right} of {len(picks)} multiple-choice answers correct")
    for i, (pick, item) in enumerate(zip(picks, quiz.multiple_choice, strict=True), start=1):
        verdict = "Correct" if pick == item.correct else "Not correct"
        st.markdown(f"**{i}. {verdict}.** Answer: {item.options[item.correct]}")
        st.caption(f'{item.explanation} Page {item.page}: "{item.quote}"')
    for i, item in enumerate(quiz.open_questions, start=len(picks) + 1):
        st.markdown(f"**{i}. Compare with:** {item.answer}")
        st.caption(f'Page {item.page}: "{item.quote}"')


# --- Reports --------------------------------------------------------------------------


def reports_tab() -> None:
    database = services()[2]
    st.subheader("Needs a second look")
    table(database.needing_review(), "Nothing to review.")
    st.subheader("Invoice totals by month")
    table(database.monthly_totals(), "No invoices yet.")
    st.subheader("Payments still to come")
    table(database.due_after(date.today()), "No upcoming payments.")
    st.subheader("All invoices")
    table(database.invoices(), "No invoices yet.")
    st.subheader("All application forms")
    table(database.application_forms(), "No application forms yet.")


st.set_page_config(page_title="DocQuorum", layout="centered")
st.title("DocQuorum")
st.caption(
    "Reads your documents, checks every value against the text, and shows what needs a second look."
)
tabs = st.tabs(["Extract", "Ask", "Study", "Reports"])
for tab, content in zip(tabs, (extract_tab, ask_tab, study_tab, reports_tab), strict=True):
    with tab:
        content()
