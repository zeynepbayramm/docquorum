import json

import pytest

from docquorum.agents.verifier import Candidate, Verification
from docquorum.aggregation import Strategy, aggregate
from docquorum.ingestion import Document, Page
from docquorum.llm import FakeClient
from docquorum.schemas import DocumentType

DOCUMENT = Document(name="x.pdf", pages=[Page(number=1, text="some text")])


def run(strategy, options, client=None):
    return aggregate(
        strategy,
        client or FakeClient([]),
        "judge",
        DOCUMENT,
        DocumentType.INVOICE,
        Verification(candidates={"total": options}),
    )


def option(value, agents, in_text=None, supported=None):
    return Candidate(value=value, agents=list(agents), in_text=in_text, supported=supported)


def test_majority_wins_and_agent_a_breaks_ties():
    result = run(Strategy.MAJORITY, [option(1.0, "A"), option(2.0, "BC")])
    assert (result.values["total"], result.confidence["total"]) == (2.0, 0.67)

    tie = run(Strategy.MAJORITY, [option(1.0, "A"), option(2.0, "B"), option(3.0, "C")])
    assert tie.values["total"] == 1.0


def test_strong_evidence_can_outweigh_the_majority():
    options = [option(90.0, "AB", True, False), option(1250.5, "C", True, True)]
    assert run(Strategy.MAJORITY, options).values["total"] == 90.0
    # Two votes at 0.6 beat one vote at 1.0, so a rejected but printed value still wins...
    assert run(Strategy.WEIGHTED, options).values["total"] == 90.0
    # ...while two votes for a value that is not printed do not.
    options = [option(91.0, "AB", False, False), option(1250.5, "C", True, True)]
    assert run(Strategy.WEIGHTED, options).values["total"] == 1250.5


def test_weighted_drops_a_value_both_checks_reject():
    result = run(Strategy.WEIGHTED, [option(7.0, "ABC", False, False)])
    assert result.values["total"] is None
    assert run(Strategy.MAJORITY, [option(7.0, "ABC", False, False)]).values["total"] == 7.0


def test_judge_is_skipped_when_all_agents_agree():
    result = run(Strategy.JUDGE, [option(1.0, "ABC", True)])
    assert (result.values["total"], result.calls) == (1.0, 0)


def test_judge_choice_is_mapped_back_through_the_shuffle():
    options = [option(1.0, "AB"), option(None, "C")]

    def pick_null(request):
        line = next(x for x in request.messages[1].content.splitlines() if "not in the doc" in x)
        return json.dumps({"total": int(line.strip()[0])})

    fake = FakeClient(pick_null)
    result = run(Strategy.JUDGE, options, fake)

    assert (result.values["total"], result.calls) == (None, 1)
    assert fake.requests[0].json_schema["properties"]["total"]["enum"] == [1, 2]


def test_failed_judge_falls_back_to_the_majority():
    result = run(Strategy.JUDGE, [option(1.0, "A"), option(2.0, "BC")])
    assert result.values["total"] == 2.0
    assert result.error


@pytest.mark.parametrize("strategy", Strategy)
def test_no_answer_from_any_agent_gives_null(strategy):
    result = run(strategy, [])
    assert (result.values["total"], result.confidence["total"]) == (None, 0.0)
