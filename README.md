# DocQuorum

[![CI](https://github.com/zeynepbayramm/docquorum/actions/workflows/ci.yml/badge.svg)](https://github.com/zeynepbayramm/docquorum/actions/workflows/ci.yml)

DocQuorum has three language models read the same invoice or application form, looks up every value they return in the text of the document, and combines the answers into one. All models run locally through [Ollama](https://ollama.com).

It exists to test an assumption that many agent projects start from: that several agents are more reliable than one. On 30 labelled documents, they were not. The best combination corrected a single field compared with one good model, and took almost four times as long. Three small models voting together did worse than the best of the three on its own.

The same documents were then scanned, to see whether voting pays off when reading gets harder. For the larger models it did not: when the text recognition misreads a value, all three agents read the same wrong text.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/results-dark.svg">
  <img alt="Field F1 with 95% intervals. Larger models: agents A and B 0.989, agent C 0.904, majority vote 0.989, judge 0.987, weighted vote 0.993. Small models: A 0.902, B 0.919, C 0.968, majority 0.957, judge 0.935, weighted 0.963." src="docs/images/results-light.svg">
</picture>

The app follows that result. By default one model reads the document and ordinary code checks its answers. The three-agent mode is still there, because seeing where models disagree is useful even when the vote is not.

[One invoice from start to finish](#one-invoice-from-start-to-finish) · [The experiment](#the-experiment) · [What went wrong](#what-went-wrong) · [Run it yourself](#run-it-yourself) · [Code map](#code-map)

## One invoice from start to finish

The easiest way to explain the system is to follow a document through it. [`examples/invoice_tr.pdf`](examples/invoice_tr.pdf) is a two-page Turkish invoice from an invented stationery company. The text on its second page ends like this:

```text
Önceki Dönem Bakiyesi 5.311,25 TL      previous balance
Kalemler Toplamı 68.817,67 TL          sum of the lines
İndirim 3.440,88 TL                    discount
Matrah 65.376,79 TL                    taxable amount
KDV %10 2.870,04 TL
KDV %20 7.335,27 TL
Toplam KDV 10.205,31 TL                total VAT
KDV Dahil Toplam 75.582,10 TL          total including VAT
Alınan Ön Ödeme 30.232,84 TL           advance payment
Kalan Bakiye 45.349,26 TL              remaining balance
```

A person knows which of these is the subtotal. A model has to choose among several numbers that all look plausible.

### Three agents read it

Each agent fills in the same ten fields. A field may be null, but it may not be left out, so a model has to say explicitly that something is missing.

| Agent | Model | How it works |
|---|---|---|
| A | qwen3.5:9b | Fills in the fields directly |
| B | gemma4:e4b | Same prompt, different model family |
| C | qwen3.5:9b | Must copy the passage that proves a value before it may state the value |

The agents are different on purpose. Asking one model the same question three times mostly returns the same mistake three times. On this invoice they agreed on eight fields and disagreed on two:

![Table of the agents' answers. For the subtotal, A and C answered 65,376.79 and B answered 68,817.67. For the invoice number, A and B answered KS-2026-4294 and C answered that it is not in the document.](docs/images/agents.png)

Agent B took the sum of the lines and missed the discount. Agent C claimed that the invoice has no number, although it is printed at the top of the first page.

### The verifier looks for proof

First, plain code searches the document for each value. This needs no model and catches invented values, but it has to know that `65.376,79` and `65,376.79` are the same amount and that `19.11.2026` is 2026-11-19.

The lookup cannot settle the subtotal, because both candidates are printed on the page. Such cases go to a second model, gpt-oss:20b, which is asked whether the value belongs to that particular field. When all agents agree on a printed value, nobody is asked, and that is most of the time.

In the run shown above, the verifier model failed ([more on that below](#what-went-wrong)), which is why its column is empty. The system then carries on with the lookup alone and tells the user.

### The answers are combined

There are three ways to do this, and comparing them is the point of the project:

- `majority` takes the most common answer.
- `judge` shows the document and the competing answers to another model, in random order and without revealing who said what.
- `weighted` lets an answer count more when there is proof for it.

For the weighted vote, a value starts with 0.2 points, gets 0.4 if it is printed in the document and 0.4 if the verifier supports it. "Not in the document" is worth 0.5, since absence cannot be looked up. The points are multiplied by the number of agents behind the answer. For the invoice number that means 2 × 1.0 for `KS-2026-4294` against 1 × 0.5 for "not there", so the printed number wins with a confidence of 2.0 / 2.5 = 80%. If the winner is neither printed nor supported, the field is left empty.

These points were chosen by hand before the evaluation and were not tuned afterwards.

### The result is checked and stored

Two last rules look at the document as a whole: do the amounts add up, and are the dates in order? Problems are reported but never corrected. An invoice with a wrong total should be recorded with its wrong total, and a person should hear about it.

The values go into a SQL database. If a field is uncertain or a rule found a problem, the document waits on the Review tab, where a person compares the values with the text, corrects them and approves. The database keeps the original value next to each correction, so it also shows where the models are weak.

```mermaid
flowchart LR
    P[PDF] --> T[Text, page by page]
    T --> A[Agent A] & B[Agent B] & C[Agent C]
    A & B & C --> V[Verifier:<br/>text lookup,<br/>then a model]
    V --> G[Combine:<br/>majority, judge<br/>or weighted]
    G --> K[Consistency<br/>rules] --> D[(SQL)]
    T --> X[(Vector index)] --> Q[Questions]
    T --> Z[Quiz]
```

## The experiment

### The documents

The test set has 20 invoices and 10 application forms, half in Turkish and half in English. They are synthetic: a script picks the values first and prints them into a PDF afterwards, so the labels are correct by construction and no real person's data is involved.

Six documents are plain. The other 24 contain look-alikes, such as the buyer's tax number near the seller's or a referee's phone number near the applicant's. Many of them add a second difficulty: more than 25 invoice lines, missing fields whose look-alikes are still there, a total that does not add up, or digits turned into letters as in a bad scan (`2O26`, `l.25O,5O`).

Prompts were developed on 12 separate documents. The comparisons were [written down before the final run](docs/experiments.md#plan-for-the-final-run), and the 30 test documents were run once.

### The numbers

F1 combines two questions: how many of the values in the documents were found, and how many of the returned values were right. "Invented" counts answers for fields that the document does not contain; there are 21 of those.

| | Larger models | | | Small models | | |
|---|---|---|---|---|---|---|
| | **F1** | **Invented** | **Seconds** | **F1** | **Invented** | **Seconds** |
| Agent A | 0.989 | 0 | 2.7 | 0.902 | 6 | 1.2 |
| Agent B | 0.989 | 0 | 1.3 | 0.919 | 4 | 1.1 |
| Agent C | 0.904 | 0 | 5.1 | 0.968 | 0 | 1.3 |
| `majority` | 0.989 | 0 | 9.1 | 0.957 | 3 | 3.6 |
| `judge` | 0.987 | 0 | 11.0 | 0.935 | 5 | 3.8 |
| `weighted` | 0.993 | 0 | 10.3 | 0.963 | 5 | 3.8 |

The larger agents are the ones introduced above. The small ones are qwen3.5:2b, gemma4:e2b and ministral-3:3b, with gemma4:e2b also acting as verifier and judge. Seconds are per document on a laptop with an RTX 5070 Ti (12 GB), with documents processed in batches. [docs/results](docs/results) has the full tables with intervals and results for each kind of difficulty, and `python evaluation\run_eval.py --show docs\results\dataset-standard.json` prints precision, recall and latency percentiles.

### What they mean

With the larger models there was little left to gain. Agents A and B each got three fields wrong out of 290. The weighted vote got two wrong. That difference is one field, and the 95% interval for it starts at zero.

The small models left more room, and combining them still did not help. ministral-3:3b scored 0.968 alone, and adding two weaker colleagues pulled the result down to 0.963 at best. All three strategies also stayed behind both larger models.

The vote did do one thing well. In both teams, `majority` ended above the average of its members (0.989 against 0.961, and 0.957 against 0.930). If you cannot test which of your models is the weak one, voting limits the damage. If you can test it, pick the best model and skip the vote.

Making agent C quote its evidence first had an effect that F1 hides. It found only 82.5% of the values, against 98.9% for the same model without that instruction, but every single value it returned was right. The instruction made the model cautious. On clean documents that is useful if a wrong amount costs you more than an empty field. On scans the advantage disappeared, as the next section shows.

A weak second opinion can be worse than none. In the small team, the judge and the weighted vote invented more values than the simple vote, because the small model they consult fell for look-alikes too.

### The same documents, scanned

On clean documents the best agent made three mistakes, so voting had nearly nothing to correct. To give it a real chance, the 30 documents were turned into scans, one decent set and one poor set, and read back with Tesseract. The [expectation written down beforehand](docs/experiments.md#plan-for-the-scanned-documents) was that combining agents would help more as the documents get worse.

| F1 | Clean | Good scan | Poor scan |
|---|---|---|---|
| Larger models: best single agent (A) | 0.989 | 0.979 | 0.923 |
| `majority` | 0.989 | 0.979 | 0.925 |
| `judge` | 0.987 | 0.972 | 0.927 |
| `weighted` | 0.993 | 0.978 | 0.921 |
| Small models: best single agent (C) | 0.968 | 0.938 | 0.868 |
| `majority` | 0.957 | 0.939 | 0.883 |
| `judge` | 0.935 | 0.917 | 0.855 |
| `weighted` | 0.963 | 0.939 | 0.886 |

For the larger models it did not happen. Single agents made eight times as many mistakes on the poor scans, and voting still changed almost nothing. The reason is visible in the mistakes themselves. Of the 22 that `majority` made, 17 concern values that Tesseract had already misread, and in 12 cases all three agents gave the same wrong answer. When the text says `ET-2026-7538` instead of `FT-2026-7538`, three readers of that text agree on the wrong number. Voting removes mistakes that agents make independently, and these are not independent.

For the small models the results lean the expected way, from slightly behind the best agent to slightly ahead of it. With 30 documents, that could still be chance.

This also shows what to improve next. A better model or a fourth agent would work with the same damaged text. A second OCR engine, or a model that looks at the picture itself, would bring in new information.

Agreement is therefore not proof. The app looks at more than votes: values that rest on unclear words also go to review. With `weighted`, that rule would have held back all 7 documents with mistakes among the good scans and 14 of 17 among the poor ones. The price is that 17 and 24 of the 30 documents wait for a person.

### What they do not mean

Thirty tidy, computer-made documents are a narrow base. Real invoices come in far more layouts. The scans are simulated as well, and they show the same 30 documents, so they are not a fresh sample. The confidence shown in the app helps to sort fields for review and is not a probability.

## What went wrong

The [experiment log](docs/experiments.md) has the complete story. These are the parts that changed the project.

**The first test was too easy.** Two of the three agents scored 100% on the first development set. No strategy can beat that, so the set could not answer the question. The generator was rewritten to produce the look-alikes, long tables and scan errors described above.

**One question was badly phrased.** On the harder documents, agents kept returning the sum of the lines as the subtotal. The field was described to them as "Amount before tax", which fits both numbers. The description now says "after discounts", and that fault was in the definition, not in the models.

**The proof checker accepted the classic mistake.** An early version read `1.250,50` in every way it could, including as 1.25. Misreading a Turkish amount by the English rules is the most likely error, and the checker would have confirmed it. A unit test caught this before any model was involved.

**The evaluation hid how slow the app was.** The evaluation runs all documents through one model before loading the next. The app handles one document at a time, so it had to swap models in graphics memory, and a single invoice took about two minutes. Together with the results, this is why the app now uses one agent by default.

**The verifier model crashes.** gpt-oss:20b stopped with a stack buffer error on some documents under Ollama 0.40 on Windows. During the final run this affected three calls, which used their fallbacks. The run was not repeated.

## Run it yourself

You need Python 3.12 or newer and [Ollama](https://ollama.com). For the default mode, two models are enough (about 8 GB):

```powershell
git clone https://github.com/zeynepbayramm/docquorum.git
cd docquorum

ollama pull qwen3.5:9b
ollama pull bge-m3

py -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\streamlit run app\main.py
```

On Linux and macOS, use `python3 -m venv .venv` and `.venv/bin/` in place of `.venv\Scripts\`. The app opens at http://localhost:8501, and every screen has an example file to try.

For the three-agent mode, also pull `gemma4:e4b-it-q4_K_M` and `gpt-oss:20b` (about 20 GB more). `docquorum check` then tells you whether every model responds.

![The app after reading the example invoice](docs/images/extract.png)

Besides extraction, the app answers questions about documents you add to its library. Each answer names the page it came from, and if the documents do not contain the answer, it says so. A third screen turns lecture notes into a quiz and drops every question whose supporting sentence cannot be found in the notes.

![A Turkish question about lecture notes, answered with a page reference](docs/images/ask.png)

The [user guide](docs/user_guide.md) covers each screen, also [in Turkish](docs/kullanim_kilavuzu.md).

Scans and photos work too, with [Tesseract](https://github.com/tesseract-ocr/tesseract) installed. On Windows, `scripts\setup_ocr.cmd` does that and fetches the Turkish and English language data. On Linux, install `tesseract-ocr` and `tesseract-ocr-tur`. Words that Tesseract was unsure about are marked, and values that depend on them go to review. Handwriting is not supported.

One limit to know before you use the app for real work: the summary above the table is written by a model. The app checks that its numbers and dates occur in the document, but not that they are attached to the right facts. Trust the table over the summary.

<details>
<summary>Docker</summary>

Ollama stays on your computer, where it can use the graphics card, and the app runs in a container:

```powershell
docker compose up --build
```

On Linux, Ollama must also listen outside localhost (`OLLAMA_HOST=0.0.0.0`) so that the container can reach it.

</details>

<details>
<summary>PostgreSQL instead of SQLite</summary>

Install the driver with `pip install -e ".[postgres]"` and set `DOCQUORUM_DATABASE_URL` in `.env`, as shown in `.env.example`. The Docker image already contains the driver.

</details>

<details>
<summary>Other models, including cloud models</summary>

Copy `.env.example` to `.env` and change the model names. Any model that [LiteLLM](https://docs.litellm.ai) supports will work. Free cloud tiers may use what you send to improve their products, so keep private documents away from them.

</details>

<details>
<summary>Command line</summary>

```powershell
docquorum read examples\invoice_tr.pdf                     # the text the models see
docquorum extract examples\invoice_tr.pdf --type invoice   # the three agents side by side
docquorum check                                            # test every configured model
```

</details>

<details>
<summary>Repeating the evaluation</summary>

```powershell
scripts\evaluate.cmd dataset
```

This pulls the small models (about 10 GB), runs both teams on the 30 documents and writes tables to `evaluation\results`. Model answers are cached, so a second run is quick. Without `dataset`, it uses the 12 development documents.

</details>

## Code map

```text
src/docquorum/
  agents/        extractor.py, verifier.py, evidence.py (the text lookup), summarizer.py
  aggregation/   the three strategies
  pipeline.py    the path of one document, from text to result
  llm/           model client, response cache, structured output with one repair attempt
  rag/           passages, embeddings, vector index, answers with sources
  education/     quiz generation
  storage/       SQL tables and reports
  ingestion/     PDFs, scans and photos to text
app/             Streamlit interface
evaluation/      document generator, labels, evaluation and plots
tests/           need neither a model nor a network connection
```

If you only read two files, read [`strategies.py`](src/docquorum/aggregation/strategies.py) and [`verifier.py`](src/docquorum/agents/verifier.py). The reasons behind the design, including the alternatives that were rejected, are in [docs/architecture.md](docs/architecture.md).

On every push, CI runs the tests on Windows and Linux, repeats the storage tests on PostgreSQL, and builds and starts the Docker image.

## License

MIT. The DejaVu fonts in `evaluation/fonts` have their own license, included next to them.
