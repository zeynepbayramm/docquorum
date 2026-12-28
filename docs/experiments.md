# Experiment log

Runs that shaped the project, including the ones that did not go as hoped.

## 28 December 2026: first run on the development set

Nine documents, local models on an RTX 5070 Ti laptop with 12 GB of graphics memory. Agent A is qwen3.5:9b, B is gemma4:e4b, and C is qwen3.5:9b with the evidence-first prompt. The verifier and judge are gpt-oss:20b.

| System | Field F1 (95% CI) | Perfect documents | Invented values | Calls/doc | Seconds/doc |
|---|---|---|---|---|---|
| Agent A | 1.000 (1.000 to 1.000) | 9/9 | 0/6 | 1.0 | 7.6 |
| Agent B | 1.000 (1.000 to 1.000) | 9/9 | 0/6 | 1.0 | 3.5 |
| Agent C | 0.928 (0.820 to 0.988) | 5/9 | 0/6 | 1.0 | 14.4 |
| majority | 1.000 (1.000 to 1.000) | 9/9 | 0/6 | 3.0 | 25.5 |
| judge | 1.000 (1.000 to 1.000) | 9/9 | 0/6 | 3.4 | 27.6 |
| weighted | 1.000 (1.000 to 1.000) | 9/9 | 0/6 | 3.4 | 31.8 |

**What it shows**

- The documents are too easy for these models. Two single agents already reach the maximum, so no strategy can improve on them, and this set cannot answer the question the project asks. An interval of 1.000 to 1.000 does not mean certainty; resampling perfect scores can only give perfect scores.
- All three strategies corrected every mistake of agent C, at three to nine times the time of a single good agent.
- Asking for evidence first made the same model worse. Nine of its ten errors were nulls for values that are printed in the document. The tenth was a misread birth year.

**What follows**

The 30 evaluation documents have not been run yet. They come from the same generator, so they need to become harder first.
