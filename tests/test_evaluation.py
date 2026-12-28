import importlib.util
import json
from pathlib import Path

import pytest

from docquorum.config import Settings
from docquorum.llm import FakeClient
from tests.fakes import answer_everything

PATH = Path(__file__).parent.parent / "evaluation" / "run_eval.py"
spec = importlib.util.spec_from_file_location("run_eval", PATH)
run_eval = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run_eval)


def test_each_kind_of_result_is_counted():
    expected = {"a": 1.0, "b": "x", "c": "y", "d": None, "e": None}
    found = {"a": 1.0, "b": "z", "c": None, "d": "invented", "e": None}

    result = run_eval.score(expected, found, calls=1, seconds=2.0)

    counts = (result.correct, result.wrong, result.missed, result.invented, result.correct_null)
    assert counts == (1, 1, 1, 1, 1)
    assert not result.perfect
    # precision 1/3 (a right; b, d false), recall 1/3 (a found; b, c not)
    assert run_eval.f1([result]) == pytest.approx(1 / 3)


def test_interval_contains_the_estimate():
    values = [0.0, 1.0] * 10
    low, high = run_eval.interval(20, lambda sample: sum(values[i] for i in sample) / 20)
    assert 0.2 < low < 0.5 < high < 0.8


def test_full_run_with_a_fake_model(monkeypatch):
    def reply(request):
        names = request.json_schema["properties"]
        if "applicant_name" in names:
            return "{" + ", ".join(f'"{name}": null' for name in names) + "}"
        return answer_everything(request)

    monkeypatch.setattr(run_eval, "build_client", lambda settings: FakeClient(reply))
    scores = run_eval.evaluate("dev_dataset", Settings(_env_file=None))

    assert list(scores) == [
        "Agent A",
        "Agent B",
        "Agent C",
        "majority",
        "judge",
        "weighted",
        "oracle",
    ]
    assert all(len(entries) == 12 for entries in scores.values())
    assert "baseline" in run_eval.table(scores, "Agent A")


def test_difficulty_table_counts_combined_challenges():
    good, bad = run_eval.Score(correct=1), run_eval.Score(missed=1)
    text = run_eval.by_difficulty({"x": [good, bad, good]}, [None, "long+noise", "long"])
    assert "easy (1) | long (2) | noise (1)" in text
    assert "| x | 1.000 | 0.667 | 0.000 |" in text


def test_every_team_is_a_valid_configuration():
    for team in run_eval.TEAMS.values():
        settings = Settings(_env_file=None, **team)
        assert all(getattr(settings, name) == value for name, value in team.items())


def test_precision_and_recall_show_which_way_a_system_errs():
    shy = run_eval.Score(correct=8, missed=2, correct_null=1, seconds=1.0)
    bold = run_eval.Score(correct=8, wrong=1, invented=1, seconds=3.0)
    text = run_eval.measures({"shy": [shy], "bold": [bold]})
    assert "| shy | 1.000 | 0.800 | 0.818 | 0% | 1.0 / 1.0 |" in text
    assert "| bold | 0.800 | 0.889 | 0.800 | 100% |" in text


def test_calibration():
    honest = run_eval.Score(confidence=[(0.5, True), (0.5, False)])
    boastful = run_eval.Score(confidence=[(1.0, True), (1.0, False)])
    assert run_eval.calibration([honest]) == (0.25, 0.0)
    assert run_eval.calibration([boastful]) == (0.5, 0.5)


@pytest.mark.parametrize("name", ["dataset_scan_good", "dataset_scan_poor"])
def test_scanned_sets_match_the_digital_documents(name):
    folder = PATH.parent / name
    labels = json.loads((folder / "labels.json").read_text(encoding="utf-8"))
    original = PATH.parent / "dataset" / "labels.json"
    assert labels == json.loads(original.read_text(encoding="utf-8"))
    assert all(document.scanned for document in run_eval.load_documents(folder, labels))


def test_mistakes_on_scans_are_traced_to_text_recognition(monkeypatch):
    monkeypatch.syspath_prepend(str(PATH.parent))
    from explain_scans import PUBLISHED, explain, review

    # The numbers in the README come from the published results.
    lost, readable, shared = explain(PUBLISHED, "dataset_scan_poor", "standard")["majority"]
    assert (lost + readable, lost, shared) == (22, 17, 12)
    assert review(PUBLISHED, "dataset_scan_poor", "standard", "weighted")[3:] == (17, 14, 24)
