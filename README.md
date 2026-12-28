# DocQuorum

[![CI](https://github.com/zeynepbayramm/docquorum/actions/workflows/ci.yml/badge.svg)](https://github.com/zeynepbayramm/docquorum/actions/workflows/ci.yml)

Several LLM agents read the same document, a verifier checks their answers against the text, and an aggregation step makes the final decision. DocQuorum measures a question that multi-agent demos often skip: **does combining agents beat a single one, and which way of combining them works best?**

It extracts data from invoices and application forms, answers questions about documents with page references, and turns lecture notes into quizzes. Everything runs on local models through Ollama, so documents never leave your computer.

![An extracted invoice with a summary, values and confidence](docs/images/extract.png)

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

The app follows the [results](#results): by default a single agent reads the document and code checks its answers against the text. The full team is one click away.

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
### Results

**Combining agents did not beat a well-chosen single agent.** On these documents, picking the right model mattered more than combining several.

| System | Standard team F1 (95% CI) | Invented | Seconds/doc | Small team F1 (95% CI) | Invented | Seconds/doc |
|---|---|---|---|---|---|---|
| Agent A | 0.989 (0.970 to 1.000) | 0/21 | 2.7 | 0.902 (0.854 to 0.943) | 6/21 | 1.2 |
| Agent B | 0.989 (0.975 to 1.000) | 0/21 | 1.3 | 0.919 (0.875 to 0.956) | 4/21 | 1.1 |
| Agent C | 0.904 (0.838 to 0.954) | 0/21 | 5.1 | 0.968 (0.949 to 0.985) | 0/21 | 1.3 |
| `majority` | 0.989 (0.970 to 1.000) | 0/21 | 9.1 | 0.957 (0.929 to 0.980) | 3/21 | 3.6 |
| `judge` | 0.987 (0.969 to 1.000) | 0/21 | 11.0 | 0.935 (0.898 to 0.967) | 5/21 | 3.8 |
| `weighted` | 0.993 (0.981 to 1.000) | 0/21 | 10.3 | 0.963 (0.936 to 0.984) | 5/21 | 3.8 |

*Standard team:* qwen3.5:9b (A), gemma4:e4b (B), qwen3.5:9b with the evidence-first prompt (C). *Small team:* qwen3.5:2b (A), gemma4:e2b (B), ministral-3:3b (C). *Invented* counts values given for fields that the document does not contain. Times are from a laptop with an RTX 5070 Ti (12 GB).

- **Standard team:** `weighted` is ahead of agent A by 0.004 (0.000 to 0.011). That is one corrected field, for almost four times the time.
- **Small team:** no strategy beats ministral-3:3b alone. Three small models together also stay behind either larger model, by 0.026 to 0.054.
- **What combining does offer:** `majority` scores above the average of its members in both teams (0.989 against 0.961, and 0.957 against 0.930). It protects against a weak agent when nobody knows which one is weak.
- **A weak verifier does harm.** In the small team, `weighted` and `judge` invented five values each, while ministral-3:3b alone invented none.
- **Asking for evidence first hurt.** The same model dropped from 0.989 to 0.904, mostly by answering "not in the document" for values that are there.

The comparisons were [fixed before the run](docs/experiments.md). During it, the server of the verifier and judge model crashed on three calls of the standard team (one `judge`, two `weighted`), which then used their fallbacks. Full tables are in [docs/results](docs/results).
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
- With Ollama 0.40 on Windows, gpt-oss:20b crashed repeatedly on some documents. The app then continues without the verifier or judge and says so. `DOCQUORUM_VERIFIER_MODEL` and `DOCQUORUM_JUDGE_MODEL` select other models.
- Summaries are written by a model and not checked field by field. In one test, a date from the form was attached to the wrong fact, so rely on the table and not on the summary.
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

### What it looks like

Answers name the page they come from:

![A question about lecture notes, answered with a page reference](docs/images/ask.png)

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
