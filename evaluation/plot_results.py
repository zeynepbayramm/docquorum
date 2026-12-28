"""Draws the results chart in the README from docs/results, for light and dark pages.

Usage: pip install matplotlib, then python evaluation/plot_results.py
"""

import json
from pathlib import Path

import matplotlib.pyplot as plt
from run_eval import Score, f1, interval

DOCS = Path(__file__).parent.parent / "docs"
TEAMS = {
    "standard": (
        "Larger models",
        {
            "Agent A": "A  qwen3.5:9b",
            "Agent B": "B  gemma4:e4b",
            "Agent C": "C  qwen3.5:9b, quotes first",
        },
    ),
    "small": (
        "Small models",
        {
            "Agent A": "A  qwen3.5:2b",
            "Agent B": "B  gemma4:e2b",
            "Agent C": "C  ministral-3:3b",
        },
    ),
}
STRATEGIES = {"majority": "majority vote", "judge": "judge model", "weighted": "weighted vote"}
THEMES = {
    "light": {"ink": "#1f2328", "muted": "#59636e", "grid": "#d1d9e0", "colors": "#257de0 #f47230"},
    "dark": {"ink": "#f0f6fc", "muted": "#9198a1", "grid": "#3d444d", "colors": "#338ced #e76624"},
}


def load(team: str) -> dict[str, list[Score]]:
    data = json.loads((DOCS / "results" / f"dataset-{team}.json").read_text(encoding="utf-8"))
    return {
        system: [Score.model_validate(entry) for entry in documents.values()]
        for system, documents in data["scores"].items()
    }


def draw(theme: str) -> None:
    style = THEMES[theme]
    single, combined = style["colors"].split()
    plt.rcParams.update(
        {"font.family": "DejaVu Sans", "font.size": 10, "svg.hashsalt": "docquorum"}
    )
    figure, panels = plt.subplots(2, 1, figsize=(8.6, 5.6), sharex=True)
    for axis, (team, (title, agents)) in zip(panels, TEAMS.items(), strict=True):
        scores = load(team)
        rows = list((agents | STRATEGIES).items())
        for row, (system, label) in enumerate(rows):
            entries = scores[system]
            y = row + (0.35 if system in STRATEGIES else 0)
            color, marker = (combined, "D") if system in STRATEGIES else (single, "o")
            low, high = interval(len(entries), lambda sample, e=entries: f1([e[i] for i in sample]))
            axis.plot([low, high], [y, y], color=color, linewidth=2, solid_capstyle="round")
            axis.plot(f1(entries), y, marker, color=color, markersize=8)
            seconds = sum(entry.seconds for entry in entries) / len(entries)
            axis.text(0.826, y, label, ha="right", va="center", color=style["ink"])
            axis.text(1.018, y, f"{f1(entries):.3f}", ha="center", va="center", color=style["ink"])
            axis.text(1.044, y, f"{seconds:.1f} s", ha="center", va="center", color=style["muted"])
        axis.set_ylim(5.8, -0.6)
        axis.set_xlim(0.83, 1.004)
        axis.set_yticks([])
        axis.set_xticks([0.85, 0.90, 0.95, 1.00])
        axis.tick_params(length=0, colors=style["muted"])
        axis.grid(axis="x", color=style["grid"], linewidth=0.8)
        axis.set_axisbelow(True)
        axis.patch.set_alpha(0)
        for spine in axis.spines.values():
            spine.set_visible(False)
        axis.text(0.826, -1.0, title, ha="right", weight="bold", color=style["ink"])
        axis.text(1.018, -1.0, "F1", ha="center", color=style["muted"])
        axis.text(1.044, -1.0, "per doc", ha="center", color=style["muted"])
    panels[1].set_xlabel("Field F1 on 30 documents, with 95% interval", color=style["muted"])
    handles = [
        plt.Line2D([], [], color=color, marker=marker, linewidth=2, markersize=8, label=label)
        for color, marker, label in (
            (single, "o", "one agent"),
            (combined, "D", "three agents combined"),
        )
    ]
    figure.legend(
        handles=handles, loc="upper left", bbox_to_anchor=(0.3, 1.0), ncols=2,
        frameon=False, labelcolor=style["ink"],
    )  # fmt: skip
    figure.subplots_adjust(left=0.31, right=0.84, top=0.87, bottom=0.09, hspace=0.28)
    figure.savefig(
        DOCS / "images" / f"results-{theme}.svg", transparent=True, metadata={"Date": None}
    )
    plt.close(figure)


if __name__ == "__main__":
    for name in THEMES:
        draw(name)
