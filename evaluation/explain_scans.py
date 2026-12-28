"""Asks where the mistakes on scanned documents come from: text recognition or the models.

Run evaluate_scans.cmd first, or read the published results in docs/results:
    python evaluation/explain_scans.py
"""

import ast
import json
import sys
from pathlib import Path

from run_eval import HERE, TEAMS, Score, load_documents, read_scores

from docquorum.agents.evidence import DocumentEvidence
from docquorum.agents.verifier import find_inconsistencies
from docquorum.pipeline import REVIEW_BELOW

PUBLISHED = HERE.parent / "docs" / "results"
AGENTS = ("Agent A", "Agent B", "Agent C")


def answers(entry: Score) -> dict[str, str]:
    """The wrong answers of one system for one document, by field."""
    listed = (mistake.split(": ", 1) for mistake in entry.mistakes if ", expected " in mistake)
    return {field: rest.split("got ", 1)[1].split(", expected ")[0] for field, rest in listed}


def explain(folder: Path, name: str, team: str) -> dict[str, tuple[int, int, int]]:
    """For each system: mistakes where the right value is unreadable, where it is readable,
    and mistakes that all three agents make with the same answer."""
    labels = json.loads((HERE / name / "labels.json").read_text(encoding="utf-8"))
    texts = [DocumentEvidence(d.text) for d in load_documents(HERE / name, labels)]
    scores = read_scores(folder / f"{name}-{team}.json")
    result = {}
    for system, entries in scores.items():
        unreadable = readable = shared = 0
        for i, (label, text, entry) in enumerate(zip(labels, texts, entries, strict=True)):
            for field, answer in answers(entry).items():
                truth = label["values"][field]
                if truth is None or text.contains(field, truth):
                    readable += 1
                else:
                    unreadable += 1
                shared += all(answers(scores[a][i]).get(field) == answer for a in AGENTS)
        result[system] = (unreadable, readable, shared)
    return result


def review(folder: Path, name: str, team: str, system: str) -> tuple[int, ...]:
    """Applies the rule of the Review tab to a saved result: mistakes, those on a flagged
    field, flagged fields; documents with mistakes, those that wait for review, all waiting."""
    labels = json.loads((HERE / name / "labels.json").read_text(encoding="utf-8"))
    entries = read_scores(folder / f"{name}-{team}.json")[system]
    totals = [0] * 6
    for label, document, entry in zip(
        labels, load_documents(HERE / name, labels), entries, strict=True
    ):
        wrong = answers(entry)
        # Correct answers are not stored, but they equal the label.
        values = label["values"] | {f: ast.literal_eval(answer) for f, answer in wrong.items()}
        text, clear = DocumentEvidence(document.text), DocumentEvidence(document.clear_text)
        flagged = {
            field
            for (field, value), (confidence, _) in zip(
                values.items(), entry.confidence, strict=True
            )
            if confidence < REVIEW_BELOW
            or (
                value is not None
                and text.contains(field, value)
                and not clear.contains(field, value)
            )
        }
        waits = bool(flagged or find_inconsistencies(values))
        found = (len(wrong), len(flagged & wrong.keys()), len(flagged))
        for i, count in enumerate((*found, bool(wrong), bool(wrong) and waits, waits)):
            totals[i] += count
    return tuple(totals)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    print("| Team | Scan | System | Mistakes | Value lost by OCR | Value readable | Same in all |")
    print("|---|---|---|---|---|---|---|")
    for team in TEAMS:
        for quality in ("good", "poor"):
            rows = explain(PUBLISHED, f"dataset_scan_{quality}", team)
            for system, (unreadable, readable, shared) in rows.items():
                print(
                    f"| {team} | {quality} | {system} | {unreadable + readable} | "
                    f"{unreadable} | {readable} | {shared} |"
                )

    print("\n| Team | Scan | System | Mistakes | On a flagged field | Flagged fields | ", end="")
    print("Documents with mistakes | Of these, waiting for review | All waiting |")
    print("|---|---|---|---|---|---|---|---|---|")
    for team in TEAMS:
        for quality in ("good", "poor"):
            for system in ("majority", "weighted"):
                counts = review(PUBLISHED, f"dataset_scan_{quality}", team, system)
                print(f"| {team} | {quality} | {system} | " + " | ".join(map(str, counts)) + " |")


if __name__ == "__main__":
    main()
