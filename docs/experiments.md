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

Thirty documents, run once, following the plan above. The table is in the [README](../README.md#the-numbers) and the details are in [results](results).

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

## 29 December 2026: a second look at the final run

F1 treats a wrong answer and a missing answer almost alike. Separating them changes how one result reads:

| Larger models | Precision | Recall |
|---|---|---|
| Agent A | 0.989 | 0.989 |
| Agent C, quotes first | 1.000 | 0.825 |

Agent C found fewer values, but every value it returned was correct. The earlier conclusion, that asking for evidence first "hurt", was too simple. It made the agent more cautious. Where a wrong value costs more than a missing one, that can be the better choice. With zero errors in 222 answers, the true error rate could still be somewhat above one percent.

These numbers come from the published results. Nothing was run again.

## Plan for the scanned documents

Written before any model has seen the scans.

**Question.** On clean documents, the best single agent makes three mistakes in 30 documents, so combining agents has almost nothing to correct. Does combining start to pay off when documents get worse and single agents fail more often?

**Material.** The same 30 documents, printed to pictures, damaged and read back with Tesseract. "Good" is a decent office scan. "Poor" is a pale, noisy one at 140 dpi. The strength of "poor" was set on the development documents, where about 88% of the values were still readable in the recognised text. On the 30 evaluation documents, 263 of 269 values are readable in the good scans and 248 in the poor ones. A value that text recognition destroyed can only be found if a model guesses it from the context.

**Comparisons.** As before: every strategy against agent A in the standard team and against agent C in the small team. The main comparisons are `majority` and `weighted` in the standard team on the poor scans.

**Expectation.** The lead of the strategies over agent A should grow from digital to good to poor. If it does not, the conclusion from the clean documents stands on firmer ground.

**Frozen.** Prompts, field descriptions, weights and models are unchanged. New are only the measures. The set is run once, and calls that crash are counted as fallbacks in the table.

**A weakness known in advance.** The documents are the same ones that were already analysed. No prompt was changed because of them, but this is not a fresh sample.

## 29 December 2026: results on the scanned documents

One run per set and team, on the same laptop. Full tables are in [results](results), and `python evaluation/explain_scans.py` prints the analysis of the mistakes.

**The planned comparisons.** On the poor scans, with the larger models:

| Difference to agent A | Clean | Good scan | Poor scan |
|---|---|---|---|
| `majority` | +0.000 (+0.000 to +0.000) | +0.000 (+0.000 to +0.000) | +0.002 (+0.000 to +0.006) |
| `weighted` | +0.004 (+0.000 to +0.011) | -0.002 (-0.009 to +0.004) | -0.002 (-0.009 to +0.004) |

The expectation was not met. Agent A went from 3 mistakes to 24, and combining agents still made no difference that matters. Even the `oracle`, which always picks the right answer if any agent has it, gains only 0.008. The agents had almost no right answers to offer each other.

In the small team the lead of `majority` over the best agent grew by 0.025 from clean to poor, with an interval from -0.008 to +0.059. That is the expected direction, but not a finding.

**Why (not planned, looked at afterwards).** The mistakes were sorted by whether the right value is still readable in the recognised text.

| Poor scans | Mistakes | Value lost by OCR | Value readable | Same answer from all three agents |
|---|---|---|---|---|
| Larger, agent A | 24 | 17 | 7 | 12 |
| Larger, `majority` | 22 | 17 | 5 | 12 |
| Small, agent C | 45 | 17 | 28 | 13 |
| Small, `majority` | 35 | 18 | 17 | 13 |

This explains the difference between the teams. The two larger agents without special instructions mostly fail because their input is wrong, and they all get the same input. The small models also fail on text that is perfectly readable, each in its own way, and there a vote can help.

**Quoting evidence does not protect against bad text.** On clean documents agent C (larger team) never returned a wrong value. On the scans its precision was 0.983 and 0.937, about the same as agent A with 0.985 and 0.932. A quote from a misread line is still a faithful quote.

**Confidence.** On the poor scans, `majority` was fully confident about 253 fields and wrong about 12 of them. Full agreement therefore still needs a second signal. The rule of the Review tab, which also uses the text lookup and the unclear words, was applied to the saved results:

| Larger models | Documents with mistakes | Of these, sent to review | All documents sent to review |
|---|---|---|---|
| `majority`, good | 5 | 2 | 6 |
| `weighted`, good | 7 | 7 | 17 |
| `majority`, poor | 17 | 12 | 19 |
| `weighted`, poor | 17 | 14 | 24 |

So `weighted` is no more accurate, but it knows better where to be unsure. On poor scans, that means looking at most documents.

**The verifier model matters.** On both scan sets together, gpt-oss:20b accepted 8 of 25 false claims. gemma4:e2b accepted 74 of 104, which makes it nearly useless in this role.

**Deviations.** gpt-oss:20b crashed again: one fallback for `weighted` on the good scans, two each for `weighted` and `judge` on the poor ones.

**Next question.** Three agents that read one text share its errors. Would agents with different inputs, such as a second OCR engine or a vision model reading the picture, make voting worthwhile?
