# Architecture

This document explains the decisions behind the code. For setup, see the [README](../README.md).

## One document, step by step

1. **Reading.** `ingestion` extracts text page by page. Pages without text go through Tesseract. For those pages a second version of the text is kept in which unclear words are blanked out. A value found only in the first version was read, but not reliably, and is sent to review. Recognition confidence does not change the vote, because the weights were fixed before scans were supported and changing them would need a new evaluation.
2. **Extraction.** Three agents fill in the same schema. Every field is required but may be null, so a model has to state that a value is absent. If one agent fails, the others continue and the failed one abstains.
3. **Verification.** Code looks each distinct answer up in the text, reading numbers and dates in Turkish and English formats. A model is asked only about answers that are disputed or not printed. When all agents agree on a printed value, no call is made.
4. **Aggregation.** One of three strategies picks a value for each field.
5. **Consistency.** Rules check that amounts add up and dates are in order. Problems are reported and never corrected: an invoice with a wrong total must be recorded as printed.
6. **Summary.** The summarizer receives the verified values. Code then checks that every number and date in the summary occurs in the document. This finds invented figures, but not a correct date attached to the wrong fact.
7. **Storage and review.** The result goes to the database. Documents with uncertain fields or issues wait until a person approves them. Corrections keep the original value.

## The weighted score

| Situation | Score |
|---|---|
| Base for any value | 0.2 |
| Printed in the document | + 0.4 |
| Supported by the verifier model | + 0.4 |
| Null answer | 0.5 |

A candidate's weight is its score times the number of agents that gave it. A value on which all agents agree and which is printed in the text counts as supported without a model call. If the winning value is neither printed nor supported, the field becomes null.

The numbers were set by hand before any evaluation. Fitting them to 30 documents would mostly fit noise.

## Decisions and alternatives

**Plain Python instead of an agent framework.** The flow is fixed and short. A framework such as LangGraph would pay off with loops, branching or long-running state.

**LiteLLM as the model layer.** Local and cloud models share one interface, and the choice of model is a setting.

**The judge does not see votes.** It gets the options in shuffled order without agent names. Otherwise it could follow the majority or prefer the first option.

**The verifier and the judge share a model.** This saves memory, but it also means that `judge` and `weighted` are not fully independent. Setting `DOCQUORUM_VERIFIER_MODEL` separates them.

**Ollama serves the embeddings.** `bge-m3` handles Turkish and English and needs no extra Python packages such as PyTorch.

**Passages stay within a page.** Page references are then always exact, at the price of splitting an idea that continues on the next page.

**Answers without a valid source are withheld**, and quiz questions are dropped unless their quote is found in the notes. Both rules accept fewer results in exchange for checkable ones.

**Typed SQL tables per document type.** A generic name/value table would accept new types without a schema change, but every report would need casts and pivots. A new document type needs a schema in `schemas.py` and a table in `storage/models.py`.

## Safety

Document text is untrusted. Prompts mark it as data and tell the models to ignore instructions inside it. The models cannot call tools or change anything, so a manipulated document can cause a wrong extraction but no action. The app has no login, which is why Docker publishes it on localhost only.
