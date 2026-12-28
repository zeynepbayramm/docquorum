# DocQuorum

Several LLM agents read the same document, a verifier checks each value against the source text, and an aggregation step decides the final answer. The project asks a simple question: does combining agents beat a single one, and which way of combining them works best?

> Work in progress. So far the repository contains the model client, response cache and structured output layer. Extraction, retrieval and evaluation results are on the way.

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

## License

MIT
