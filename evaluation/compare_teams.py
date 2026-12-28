"""Asks whether three small models together match one larger model.

Run run_eval.py with both teams first, then:
    python evaluation/compare_teams.py --set dev_dataset

The comparisons are fixed in advance: every strategy of the small team against agent A and
agent B of the standard team, on the same documents.
"""

import argparse
import json
import sys
from pathlib import Path

from run_eval import Score, f1, interval

from docquorum.aggregation import Strategy

RESULTS = Path(__file__).parent / "results"


def compare(small: dict[str, list[Score]], large: dict[str, list[Score]]) -> str:
    lines = [
        "| Small team | F1 | Larger single agent | F1 | Difference (95% CI) | Seconds/doc |",
        "|---|---|---|---|---|---|",
    ]
    for strategy in Strategy:
        for rival in ("Agent A", "Agent B"):
            ours, theirs = small[strategy.value], large[rival]

            def gap(
                sample: list[int], ours: list[Score] = ours, theirs: list[Score] = theirs
            ) -> float:
                return f1([ours[i] for i in sample]) - f1([theirs[i] for i in sample])

            low, high = interval(len(ours), gap)
            speeds = [sum(s.seconds for s in side) / len(side) for side in (ours, theirs)]
            lines.append(
                f"| {strategy.value} | {f1(ours):.3f} | {rival} | {f1(theirs):.3f} | "
                f"{gap(list(range(len(ours)))):+.3f} ({low:+.3f} to {high:+.3f}) | "
                f"{speeds[0]:.1f} vs {speeds[1]:.1f} |"
            )
    return "\n".join(lines)


def load(path: Path) -> dict[str, dict[str, Score]]:
    data = json.loads(path.read_text(encoding="utf-8"))["scores"]
    return {
        system: {name: Score.model_validate(entry) for name, entry in documents.items()}
        for system, documents in data.items()
    }


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--set", choices=["dataset", "dev_dataset"], default="dataset")
    name = parser.parse_args().set
    small, large = (load(RESULTS / f"{name}-{team}.json") for team in ("small", "standard"))
    documents = list(small["Agent A"])
    if documents != list(large["Agent A"]):
        sys.exit("The two results cover different documents. Run run_eval.py again.")
    report = compare(
        {system: list(entries.values()) for system, entries in small.items()},
        {system: list(entries.values()) for system, entries in large.items()},
    )
    (RESULTS / f"{name}-comparison.md").write_text(report + "\n", encoding="utf-8", newline="\n")
    print(report)


if __name__ == "__main__":
    main()
