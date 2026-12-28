# DocQuorum

[![CI](https://github.com/zeynepbayramm/docquorum/actions/workflows/ci.yml/badge.svg)](https://github.com/zeynepbayramm/docquorum/actions/workflows/ci.yml)

Several LLM agents read the same document, a verifier checks their answers against the text, and an aggregation step makes the final decision. DocQuorum measures a question that multi-agent demos often skip: **does combining agents beat a single one, and which way of combining them works best?**

It extracts data from invoices and application forms, answers questions about documents with page references, and turns lecture notes into quizzes. Everything runs on local models through Ollama, so documents never leave your computer.

## How it works

```mermaid
flowchart TD
    PDF[PDF] --> TEXT[Text by page]
    TEXT --> A[Extractor A<br/>qwen3.5, direct]
    TEXT --> B[Extractor B<br/>gemma4, direct]
    TEXT --> C[Extractor C<br/>qwen3.5, evidence first]
    A & B & C --> V[Verifier<br/>text lookup + gpt-oss]
    V --> G{Aggregation}
    G -->|majority| F[Final values]
    G -->|judge| F
    G -->|weighted| F
    F --> S[Summarizer]
    F --> DB[(SQL database)] --> R[Reports]
    TEXT --> VDB[(Chroma)] --> Q[Answers with sources]
    TEXT --> E[Quiz]
```

Three decisions shape the design:

- **Agents have different reasons to be wrong.** A and B use different models. C shares a model with A but must quote the document before it answers. Three copies of one agent would repeat the same mistake three times.
- **Confidence comes from evidence.** The system does not ask a model how sure it is. It looks the value up in the text and asks a separate model whether the value belongs to the field.
- **Strategies are compared on identical agent outputs.** Model answers are cached, so a difference in the results comes from the strategy and not from randomness.

More detail is in [docs/architecture.md](docs/architecture.md), and the runs behind the decisions are in [docs/experiments.md](docs/experiments.md).

### Aggregation strategies

| Strategy | Decision rule | Extra model calls |
|---|---|---|
| `majority` | The most common answer wins; agent A breaks ties | None |
| `judge` | A third model reads the document and settles disagreements, without seeing the vote | Up to one per document |
| `weighted` | Votes count more when the value is printed in the text and the verifier supports it; a value that fails both checks is dropped | Up to one per document |

## Evaluation

The evaluation set has 30 synthetic documents in Turkish and English: 20 invoices and 10 application forms. Six are plain. The others combine several difficulties:

- **Look-alikes:** the buyer's tax number next to the seller's, a remaining balance next to the total, a referee's phone number next to the applicant's
- **Length:** enough invoice lines to push the totals onto another page
- **Scan noise:** digits read as letters, as in `2O26` or `l.25O,5O`
- **Missing fields:** values left out while their look-alikes stay
- **Inconsistent totals:** a printed total that does not add up

Prompts are developed on 12 other documents.

Two teams answer two questions. The **standard team** (qwen3.5:9b, gemma4:e4b) shows whether combining good models improves on the best of them. The **small team** (qwen3.5:2b, gemma4:e2b, ministral-3:3b) shows whether three small models can match a larger one.

<!-- results:start -->
Results will be added here after the final run.
<!-- results:end -->

To reproduce the evaluation:

```powershell
scripts\evaluate.cmd dataset
```

### Limitations

- The documents are synthetic, digitally created and tidy. The scan noise imitates only one kind of recognition error, so results say little about real scans or unusual layouts.
- Thirty documents are few, so read the confidence intervals and not only the averages.
- In the small team, gemma4:e2b is an extractor and also the verifier and judge, so it partly judges its own answers.
- The evidence weights were set by hand. The confidence values rank fields for review and are not calibrated probabilities.
- Scanned PDFs are rejected, since there is no OCR yet.

## Setup

You need Python 3.12 or newer and [Ollama](https://ollama.com). The models take about 28 GB of disk space. Development was done on a graphics card with 12 GB of memory.

```powershell
ollama pull qwen3.5:9b
ollama pull gemma4:e4b-it-q4_K_M
ollama pull gpt-oss:20b
ollama pull bge-m3

py -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\docquorum check
.venv\Scripts\streamlit run app\main.py
```

On Linux and macOS, use `python3 -m venv .venv` and `.venv/bin/` in place of `.venv\Scripts\`.

The app opens at http://localhost:8501. The [user guide](docs/user_guide.md) explains each screen; there is also a [Turkish version](docs/kullanim_kilavuzu.md).

### Docker

Ollama stays on your computer, where it can use the graphics card. The app runs in a container:

```powershell
docker compose up --build
```

On Linux, Ollama must also listen outside localhost (`OLLAMA_HOST=0.0.0.0`) for the container to reach it.

### PostgreSQL

Results go to a local SQLite file by default. To use PostgreSQL, install the driver with `pip install -e ".[postgres]"` and set `DOCQUORUM_DATABASE_URL` in `.env`, as shown in `.env.example`. The Docker image already contains the driver.

### Smaller or cloud models

Copy `.env.example` to `.env` and change the model names. Any model that LiteLLM supports will work, including free cloud tiers. Free tiers may use what you send to improve their products, so do not process private documents with them.

## Command line

```powershell
docquorum check                                                    # test every model
docquorum read examples\invoice_tr.pdf                             # show the extracted text
docquorum extract examples\invoice_tr.pdf --type invoice           # compare the three agents
```

## Project structure

```
src/docquorum/
  ingestion/     PDF to text, page by page
  llm/           model client, response cache, structured output
  agents/        extractor, verifier, summarizer
  aggregation/   majority, judge, weighted
  rag/           passages, embeddings, vector index, answers with sources
  education/     quiz generation
  storage/       SQL tables and reports
  pipeline.py    the path of one document
app/             Streamlit interface
evaluation/      document generator, labels, evaluation script
tests/           run without a model or an internet connection
```

Run the tests with `.venv\Scripts\python -m pytest`. On every push, CI runs them on Windows and Linux, repeats the storage tests on PostgreSQL, and builds and starts the Docker image.

## License

MIT. The DejaVu fonts in `evaluation/fonts` have their own licence, included next to them.
