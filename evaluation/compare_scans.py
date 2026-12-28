"""Asks whether combining agents starts to pay off when documents get worse.

Run run_eval.py on dataset_scan_good and dataset_scan_poor first, then:
    python evaluation/compare_scans.py --team standard

The results for the digital documents are the published ones in docs/results.
"""

import argparse
import sys
from pathlib import Path

from run_eval import BASELINES, TEAMS, Score, f1, interval, read_scores

HERE = Path(__file__).parent
PUBLISHED = HERE.parent / "docs" / "results"
QUALITIES = {
    "dataset": "digital",
    "dataset_scan_good": "good scan",
    "dataset_scan_poor": "poor scan",
}


def compare(runs: dict[str, dict[str, list[Score]]], baseline: str) -> str:
    lines = [
        "| System | " + " | ".join(f"F1, {quality}" for quality in runs) + " | "
        + " | ".join(f"Difference to {baseline}, {quality}" for quality in runs) + " |",
        "|---" * (1 + 2 * len(runs)) + "|",
    ]  # fmt: skip
    for system in next(iter(runs.values())):
        values, gaps = [], []
        for scores in runs.values():
            ours, theirs = scores[system], scores[baseline]

            def gap(
                sample: list[int], ours: list[Score] = ours, theirs: list[Score] = theirs
            ) -> float:
                return f1([ours[i] for i in sample]) - f1([theirs[i] for i in sample])

            values.append(f"{f1(ours):.3f}")
            low, high = interval(len(ours), gap)
            gaps.append(
                "baseline"
                if system == baseline
                else f"{gap(list(range(len(ours)))):+.3f} ({low:+.3f} to {high:+.3f})"
            )
        lines.append(f"| {system} | " + " | ".join(values + gaps) + " |")
    return "\n".join(lines)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--team", choices=list(TEAMS), default="standard")
    team = parser.parse_args().team
    runs = {}
    for name, quality in QUALITIES.items():
        folder = PUBLISHED if name == "dataset" else HERE / "results"
        runs[quality] = read_scores(folder / f"{name}-{team}.json")
    report = compare(runs, BASELINES[team])
    target = HERE / "results" / f"scans-{team}.md"
    target.write_text(report + "\n", encoding="utf-8", newline="\n")
    print(report)


if __name__ == "__main__":
    main()
