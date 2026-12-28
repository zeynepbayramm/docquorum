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

## 28 December 2026: harder documents and a second team

The generator now adds look-alike values, long invoices, scan noise and missing fields. The standard team is the same as before. The small team is qwen3.5:2b (A), gemma4:e2b (B, also verifier and judge) and ministral-3:3b (C). Twelve development documents.

| System | Standard team F1 | Invented | Seconds/doc | Small team F1 | Invented | Seconds/doc |
|---|---|---|---|---|---|---|
| Agent A | 0.990 | 0/12 | 3.3 | 0.872 | 3/12 | 2.0 |
| Agent B | 0.932 | 0/12 | 2.2 | 0.900 | 2/12 | 2.8 |
| Agent C | 0.940 | 0/12 | 5.0 | 0.911 | 0/12 | 2.6 |
| majority | 0.981 | 0/12 | 10.5 | 0.909 | 1/12 | 7.4 |
| judge | 0.976 | 0/12 | 11.9 | 0.891 | 4/12 | 7.7 |
| weighted | 0.981 | 0/12 | 13.5 | 0.919 | 4/12 | 7.7 |

**What it shows**

- In the standard team, no strategy beats agent A alone, and each takes at least three times as long. Aggregation lifts a mixed team to nearly the level of its best member, which is useful when nobody knows in advance which member that is.
- In the small team, weighting gives the highest F1, but the lead of 0.009 is far inside the uncertainty (-0.030 to +0.050).
- The weighted strategy and the judge invented more values than majority voting in the small team. A small verifier accepts look-alikes, for example an emergency phone number as the applicant's.
- When all agents share a mistake, no strategy can repair it. The oracle row of the small team stops at 0.942.

**What was wrong with the task itself**

The most frequent error was the subtotal: agents gave the sum of the lines instead of the amount after the discount. The field was described as "Amount before tax", which fits both. That is a flaw in the definition and not in the models, so the description now says "after discounts". The currency and university fields were made clearer for the same reason.

## Plan for the final run

Written before the 30 evaluation documents were given to any model.

- Prompts, field descriptions, evidence weights and models are frozen.
- Standard team: each strategy is compared with agent A, the best single agent on the development set.
- Small team: each strategy is compared with agent C for the same reason, and with agents A and B of the standard team.
- The documents are run once, and the results are published whatever they show.

## 28 December 2026: final run

Thirty documents, run once, following the plan above. The table is in the [README](../README.md#results) and the details are in [results](results).

**Answers to the two questions**

- *Does combining good models beat the best of them?* Not in a way that matters here. Agents A and B make three mistakes each across 269 values, which leaves almost nothing to correct.
- *Can three small models match a larger one?* No. The closest strategy, `weighted`, is 0.026 behind (0.005 to 0.049 against agent A).

**Surprises**

- ministral-3:3b was the best small model by a clear margin and invented nothing. The development set had hinted at this.
- On the development set, `weighted` led the small team. On the final set it did not, which shows why that lead was not reported as a finding.
- gemma4:e4b matches qwen3.5:9b in half the time. Clearer field definitions helped it: it scored 0.932 on the development documents before they were changed. The two sets differ, so part of the gain may come from the documents.

**Deviation from the plan**

llama-server, which runs gpt-oss:20b inside Ollama, crashed on three calls. The affected fields kept the majority answer (`judge`) or the text lookup without a model verdict (`weighted`). The run was not repeated, because the plan allowed only one. The client now retries once after a server error.

**Next questions**

- Is a single agent with the text lookup, but without other agents, enough to flag its few mistakes?
- Does the picture change on real scans, where even the larger models fail more often?
