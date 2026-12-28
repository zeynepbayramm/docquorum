from docquorum.cli import check
from docquorum.config import Settings
from docquorum.llm import FakeClient
from tests.fakes import FakeEmbedder


def test_environment_overrides_defaults(monkeypatch):
    monkeypatch.setenv("DOCQUORUM_JUDGE_MODEL", "gemini/some-model")
    assert Settings(_env_file=None).judge_model == "gemini/some-model"


def test_example_env_file_matches_the_defaults():
    assert Settings(_env_file=".env.example") == Settings(_env_file=None)


def test_check_asks_each_distinct_model_once(capsys):
    fake = FakeClient(lambda _: '{"invoice_number": "TR-2041", "total": 1250.5}')

    assert check(Settings(_env_file=None), fake, FakeEmbedder()) is True

    assert len(fake.requests) == 3
    assert capsys.readouterr().out.count("OK:") == 4


def test_check_reports_misread_and_failed_models(capsys):
    # 1.250,50 read the English way is the classic mistake with Turkish invoices.
    fake = FakeClient(['{"invoice_number": "TR-2041", "total": 1.25}'])

    assert check(Settings(_env_file=None), fake, FakeEmbedder()) is False

    output = capsys.readouterr().out
    assert "MISREAD" in output
    assert "FAILED" in output
