# DocQuorum

Several LLM agents read the same document, a verifier checks each value against the source text, and an aggregation step decides the final answer. The project asks a simple question: does combining agents beat a single one, and which way of combining them works best?

> Work in progress. So far the repository contains the model layer, PDF reading and a labelled evaluation set. The agents, retrieval and evaluation results are on the way.

## Setup (Windows)

You need Python 3.12 or newer and [Ollama](https://ollama.com).

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m pytest
```

The tests need neither a model nor an internet connection. To try the real models:

```powershell
ollama pull qwen3.5:9b
ollama pull gemma4:e4b-it-q4_K_M
ollama pull gpt-oss:20b
.venv\Scripts\docquorum check
```

To use other models, including cloud ones, copy `.env.example` to `.env` and change the names.

## Evaluation set

`evaluation/dataset` holds 30 synthetic documents in Turkish and English: 20 invoices and 10 internship application forms. Ten of them are hard on purpose, with missing fields, totals that do not add up, misleading extra values, mixed date formats or a second page. Every person, company and number is invented.

The labels are correct by construction, since `evaluation/generate_dataset.py` chooses the values before printing them. To see the text the agents receive:

```powershell
.venv\Scripts\docquorum read evaluation\dataset\pdfs\invoice_18.pdf
```

The documents are clean, digitally created PDFs, so results on them say little about scans or unusual real-world layouts.

## License

MIT. The DejaVu fonts in `evaluation/fonts` have their own licence, included next to them.
