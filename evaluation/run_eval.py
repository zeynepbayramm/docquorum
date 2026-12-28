"""Compares single agents with the three aggregation strategies on labelled documents.

Usage:
    python evaluation/run_eval.py --set dev_dataset   # while changing prompts
    python evaluation/run_eval.py                     # the final 30 documents
    python evaluation/run_eval.py --team small        # three small models instead

    python evaluation/run_eval.py --set dataset_scan_poor        # the same documents, scanned
    python evaluation/run_eval.py --show docs/results/dataset-standard.json

Writes evaluation/results/<set>-<team>.json and .md. Model answers are cached, so a second
run is instant and uses exactly the same agent outputs.
"""

import argparse
import json
import random
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from docquorum.agents.extractor import build_extractors, run_extractors
from docquorum.agents.verifier import Verification, verify
from docquorum.aggregation import Strategy, aggregate
from docquorum.config import Settings
from docquorum.ingestion import Document, read_document
from docquorum.llm import build_client
from docquorum.normalize import same_value
from docquorum.schemas import DocumentType

HERE = Path(__file__).parent
SETS = ["dataset", "dataset_scan_good", "dataset_scan_poor", "dev_dataset"]
RESAMPLES = 2000

# The small team asks whether several small models can replace a larger one. Its members
# come from three model families, and it uses no larger model anywhere, not even as
# verifier or judge, because that would hand the work back to the large model.
TEAMS: dict[str, dict[str, str]] = {
    "standard": {},
    "small": {
        "extractor_a_model": "ollama_chat/qwen3.5:2b",
        "extractor_b_model": "ollama_chat/gemma4:e2b",
        "extractor_c_model": "ollama_chat/ministral-3:3b",
        "extractor_c_style": "direct",
        "verifier_model": "ollama_chat/gemma4:e2b",
        "judge_model": "ollama_chat/gemma4:e2b",
    },
}
# The best single agent of each team on the development set. Fixing it before the final run
# avoids picking a winner and measuring it on the same documents.
BASELINES = {"standard": "Agent A", "small": "Agent C"}


class Score(BaseModel):
    """Counts for one system on one document."""

    correct: int = 0  # the value is in the document and was found
    wrong: int = 0  # the value is in the document, but another one was returned
    missed: int = 0  # the value is in the document, null was returned
    invented: int = 0  # the value is not in the document, something was returned
    correct_null: int = 0
    calls: int = 0
    seconds: float = 0.0
    tokens: int = 0
    mistakes: list[str] = []
    # Confidence and correctness of every field, for the strategies.
    confidence: list[tuple[float, bool]] = []
    # What the verifier model said about a claim, and whether the claim was right.
    verdicts: list[tuple[bool, bool]] = []

    @property
    def perfect(self) -> bool:
        return not (self.wrong or self.missed or self.invented)


def score(expected: dict[str, Any], found: dict[str, Any], calls: int, seconds: float) -> Score:
    result = Score(calls=calls, seconds=seconds)
    for name, truth in expected.items():
        value = found.get(name)
        if truth is None:
            kind = "correct_null" if value is None else "invented"
        elif value is None:
            kind = "missed"
        else:
            kind = "correct" if same_value(value, truth) else "wrong"
        setattr(result, kind, getattr(result, kind) + 1)
        if kind in ("wrong", "missed", "invented"):
            result.mistakes.append(f"{name}: {kind}, got {value!r}, expected {truth!r}")
    return result


def right(value: Any, truth: Any) -> bool:
    return value is None if truth is None else value is not None and same_value(value, truth)


def verdicts_of(verification: Verification, expected: dict[str, Any]) -> list[tuple[bool, bool]]:
    return [
        (option.supported, right(option.value, expected[name]))
        for name, options in verification.candidates.items()
        for option in options
        if option.supported is not None
    ]


def load_documents(folder: Path, labels: list[dict[str, Any]]) -> list[Document]:
    """Scans come with their recognised text, so results do not depend on the OCR version."""
    recognised = folder / "recognised.json"
    if not recognised.is_file():
        return [read_document(folder / label["file"]) for label in labels]
    texts = json.loads(recognised.read_text(encoding="utf-8"))
    return [Document.model_validate(texts[label["id"]]) for label in labels]


def f1(scores: list[Score]) -> float:
    """Micro F1 over fields. A wrong value costs twice: a false hit and a miss."""
    correct = sum(s.correct for s in scores)
    false_hits = sum(s.wrong + s.invented for s in scores)
    misses = sum(s.wrong + s.missed for s in scores)
    return 2 * correct / (2 * correct + false_hits + misses) if correct else 0.0


def interval(count: int, statistic: Callable[[list[int]], float]) -> tuple[float, float]:
    """95% bootstrap interval. Whole documents are resampled, because fields of the same
    document tend to fail together."""
    rng = random.Random(0)
    values = sorted(
        statistic([rng.randrange(count) for _ in range(count)]) for _ in range(RESAMPLES)
    )
    return values[int(RESAMPLES * 0.025)], values[int(RESAMPLES * 0.975) - 1]


def evaluate(name: str, settings: Settings) -> dict[str, list[Score]]:
    folder = HERE / name
    labels = json.loads((folder / "labels.json").read_text(encoding="utf-8"))
    documents = [
        (document, DocumentType(label["document_type"]))
        for document, label in zip(load_documents(folder, labels), labels, strict=True)
    ]
    client = build_client(settings)
    extractors = build_extractors(settings)
    print(f"Extracting from {len(documents)} documents with {len(extractors)} agents...")
    extractions = run_extractors(client, extractors, documents)

    systems = [f"Agent {extractor.name}" for extractor in extractors]
    systems += [strategy.value for strategy in Strategy]
    scores: dict[str, list[Score]] = {system: [] for system in [*systems, "oracle"]}
    print("Verifying and combining...")
    for label, (document, kind), results in zip(labels, documents, extractions, strict=True):
        expected = label["values"]
        for result in results:
            entry = score(expected, result.values, result.calls, result.latency_seconds)
            entry.tokens = result.tokens
            if result.error:
                entry.mistakes = [f"agent failed: {result.error[:200]}"]
            scores[f"Agent {result.agent}"].append(entry)
        calls = sum(result.calls for result in results)
        seconds = sum(result.latency_seconds for result in results)
        tokens = sum(result.tokens for result in results)

        verification = verify(client, settings.verifier_model, document, kind, results)
        for strategy in Strategy:
            final = aggregate(strategy, client, settings.judge_model, document, kind, verification)
            # Only the weighted strategy needs the verifier's model call.
            weighted = strategy is Strategy.WEIGHTED
            entry = score(
                expected,
                final.values,
                calls + final.calls + weighted * verification.calls,
                seconds + final.latency_seconds + weighted * verification.latency_seconds,
            )
            entry.tokens = tokens + final.tokens + weighted * verification.tokens
            entry.confidence = [
                (final.confidence[field], right(final.values[field], truth))
                for field, truth in expected.items()
            ]
            if weighted:
                entry.verdicts = verdicts_of(verification, expected)
            problem = final.error or (weighted and verification.error)
            if problem:
                entry.mistakes.append(f"fallback used: {problem[:200]}")
            scores[strategy.value].append(entry)

        # Upper limit for any strategy that has to choose among the given answers.
        best = {
            field: next(
                (r.values[field] for r in results if r.values and same_value(r.values[field], v)),
                results[0].values.get(field),
            )
            for field, v in expected.items()
        }
        scores["oracle"].append(score(expected, best, 0, 0.0))
    return scores


def table(scores: dict[str, list[Score]], baseline: str) -> str:
    count = len(next(iter(scores.values())))
    lines = [
        f"| System | Field F1 (95% CI) | Difference to {baseline} (95% CI) | "
        "Perfect documents | Invented values | Calls/doc | Seconds/doc |",
        "|---|---|---|---|---|---|---|",
    ]
    for system, entries in scores.items():

        def resampled(sample: list[int], entries: list[Score] = entries) -> float:
            return f1([entries[i] for i in sample])

        def difference(sample: list[int], entries: list[Score] = entries) -> float:
            return f1([entries[i] for i in sample]) - f1([scores[baseline][i] for i in sample])

        low, high = interval(count, resampled)
        if system == baseline:
            gap = "baseline"
        else:
            gap_low, gap_high = interval(count, difference)
            gap = f"{difference(list(range(count))):+.3f} ({gap_low:+.3f} to {gap_high:+.3f})"
        absent = sum(s.invented + s.correct_null for s in entries)
        cost = (
            ("-", "-")
            if system == "oracle"
            else (
                f"{sum(s.calls for s in entries) / count:.1f}",
                f"{sum(s.seconds for s in entries) / count:.1f}",
            )
        )
        lines.append(
            f"| {system} | {f1(entries):.3f} ({low:.3f} to {high:.3f}) | {gap} | "
            f"{sum(s.perfect for s in entries)}/{count} | "
            f"{sum(s.invented for s in entries)}/{absent} | {cost[0]} | {cost[1]} |"
        )
    return "\n".join(lines)


def quantile(values: list[float], share: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(share * len(ordered)))]


def measures(scores: dict[str, list[Score]]) -> str:
    """What a single F1 value hides: which way a system errs, and what it costs."""
    lines = [
        "| System | Precision | Recall | Accuracy | Invention rate | "
        "Seconds p50 / p95 | Tokens/doc | Fallbacks |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for system, entries in scores.items():
        if system == "oracle":
            continue
        correct, wrong, missed, invented, null = (
            sum(getattr(entry, kind) for entry in entries)
            for kind in ("correct", "wrong", "missed", "invented", "correct_null")
        )
        returned, present = correct + wrong + invented, correct + wrong + missed
        seconds = [entry.seconds for entry in entries]
        tokens = sum(entry.tokens for entry in entries) / len(entries)
        fallbacks = sum("fallback used" in m for entry in entries for m in entry.mistakes)
        lines.append(
            f"| {system} | {correct / max(returned, 1):.3f} | {correct / max(present, 1):.3f} | "
            f"{(correct + null) / (present + invented + null):.3f} | "
            f"{invented / max(invented + null, 1):.0%} | "
            f"{quantile(seconds, 0.5):.1f} / {quantile(seconds, 0.95):.1f} | "
            f"{f'{tokens:.0f}' if tokens else 'not recorded'} | {fallbacks} |"
        )
    return "\n".join(lines)


def calibration(entries: list[Score], bins: int = 5) -> tuple[float, float]:
    """Brier score and expected calibration error. Zero is perfect for both."""
    pairs = [pair for entry in entries for pair in entry.confidence]
    brier = sum((confidence - correct) ** 2 for confidence, correct in pairs) / len(pairs)
    groups: dict[int, list[tuple[float, bool]]] = {}
    for confidence, correct in pairs:
        groups.setdefault(min(int(confidence * bins), bins - 1), []).append((confidence, correct))
    error = sum(
        abs(sum(confidence for confidence, _ in group) - sum(correct for _, correct in group))
        for group in groups.values()
    )
    return brier, error / len(pairs)


def trust(scores: dict[str, list[Score]]) -> str:
    """How far the confidence values and the verifier model can be trusted."""
    lines = ["| Strategy | Brier score | Calibration error | Wrong fields |", "|---|---|---|---|"]
    for system, entries in scores.items():
        if not any(entry.confidence for entry in entries):
            continue
        brier, error = calibration(entries)
        wrong = sum(not correct for entry in entries for _, correct in entry.confidence)
        lines.append(f"| {system} | {brier:.3f} | {error:.3f} | {wrong} |")
    verdicts = [verdict for entries in scores.values() for e in entries for verdict in e.verdicts]
    if verdicts:
        agreed = sum(said == true for said, true in verdicts)
        fooled = sum(said and not true for said, true in verdicts)
        false = sum(not true for _, true in verdicts)
        lines += [
            "",
            f"The verifier model judged {len(verdicts)} claims and was right about {agreed}. "
            f"It accepted {fooled} of the {false} false ones.",
        ]
    return "\n".join(lines) if len(lines) > 2 else "Not recorded for this run."


def read_scores(path: Path) -> dict[str, list[Score]]:
    data = json.loads(path.read_text(encoding="utf-8"))["scores"]
    return {
        system: [Score.model_validate(entry) for entry in documents.values()]
        for system, documents in data.items()
    }


def by_difficulty(scores: dict[str, list[Score]], challenges: list[str | None]) -> str:
    """F1 for each kind of difficulty. A document can count in several columns."""
    kinds = ["easy", *sorted({kind for c in challenges if c for kind in c.split("+")})]
    groups = {
        kind: [i for i, c in enumerate(challenges) if kind in (c or "easy").split("+")]
        for kind in kinds
    }
    groups = {kind: members for kind, members in groups.items() if members}
    lines = [
        "| System | " + " | ".join(f"{kind} ({len(m)})" for kind, m in groups.items()) + " |",
        "|---" * (len(groups) + 1) + "|",
    ]
    for system, entries in scores.items():
        cells = [f"{f1([entries[i] for i in members]):.3f}" for members in groups.values()]
        lines.append(f"| {system} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--set", choices=SETS, default="dataset")
    parser.add_argument("--team", choices=list(TEAMS), default="standard")
    parser.add_argument("--show", type=Path, help="print the measures of a saved result")
    arguments = parser.parse_args()
    if arguments.show:
        scores = read_scores(arguments.show)
        print(f"{measures(scores)}\n\n{trust(scores)}")
        return
    name = arguments.set

    settings = Settings(**TEAMS[arguments.team])
    scores = evaluate(name, settings)
    labels = json.loads((HERE / name / "labels.json").read_text(encoding="utf-8"))
    challenges = [label["challenge"] for label in labels]
    report = "\n\n".join(
        [
            table(scores, BASELINES[arguments.team]),
            "What F1 hides:",
            measures(scores),
            "Confidence and verifier:",
            trust(scores),
            "Field F1 by difficulty:",
            by_difficulty(scores, challenges),
        ]
    )

    results = HERE / "results"
    results.mkdir(exist_ok=True)
    details = {
        "models": settings.models_by_role(),
        "scores": {
            system: {
                label["id"]: entry.model_dump()
                for label, entry in zip(labels, entries, strict=True)
            }
            for system, entries in scores.items()
        },
    }
    (results / f"{name}-{arguments.team}.json").write_text(
        json.dumps(details, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    (results / f"{name}-{arguments.team}.md").write_text(
        report + "\n", encoding="utf-8", newline="\n"
    )

    print(f"\n{report}\n")
    for system, entries in scores.items():
        print(f"{system}:")
        for label, entry in zip(labels, entries, strict=True):
            for mistake in entry.mistakes:
                print(f"  {label['id']} ({label['challenge'] or 'easy'}) {mistake}")


if __name__ == "__main__":
    main()
