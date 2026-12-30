import json
from decimal import Decimal

import pytest

from agent import practice, workflow
from agent.workflow import Case, run_review
from rag.model import ModelFailed

VALUES = {"gross_salary": "40000", "loan_emi": "15500", "report_emi": "15500",
          "existing_emi": "15500", "credit_score": "750", "overdue": "0"}


def case(missing=(), unchecked=(), **values):
    return Case("Test Person", Decimal(100000), Decimal(12), 24, missing, unchecked, VALUES | values)


@pytest.fixture
def ai(monkeypatch):
    """Stand in for the AI: gives these replies in order, and keeps the requests."""
    class Fake:
        replies, requests = [], []

    fake = Fake()
    fake.replies, fake.requests = [], []

    def chat(messages, **options):
        fake.requests.append(json.dumps(messages))
        reply = fake.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply
    monkeypatch.setattr(workflow, "chat", chat)
    monkeypatch.setattr(practice, "chat", chat)
    return fake


def notes(*texts):
    return {"content": json.dumps({"notes": texts})}


def test_missing_document_stops_before_the_rules(ai):
    state = run_review(case(missing=("salary slip",)))
    assert state["problem"] == "Missing: salary slip."
    assert "results" not in state and "memo" not in state
    assert ai.requests == []


def test_unchecked_value_stops_before_the_rules(ai):
    state = run_review(case(unchecked=("overdue",)))
    assert "overdue" in state["problem"] and "results" not in state


def test_no_flags_means_no_ai(ai):
    state = run_review(case(existing_emi="0"))
    assert "To look into" not in state["memo"]
    assert ai.requests == []


def test_notes_are_marked_as_ai(ai):
    ai.replies = [notes("The EMIs come to 50.52%. Ask about other income.")]
    memo = run_review(case())["memo"]
    assert "written by AI" in memo and "Ask about other income." in memo
    assert "4.1" in ai.requests[0] and "40% of" in ai.requests[0]


@pytest.mark.parametrize("bad, reason", [
    (notes("The EMIs come to 70%."), "70"),
    (notes("You should reject this loan."), "reject"),
    (notes("I suggest approving it."), "approving"),
    (notes("One.", "Two."), "one note for each"),
    (notes(" "), "one note for each"),
    ({"content": "not JSON"}, "right form"),
])
def test_bad_notes_are_tried_once_more_and_then_left_out(ai, bad, reason):
    ai.replies = [bad, notes("Ask about other income.")]
    state = run_review(case())
    assert "Ask about other income." in state["memo"]
    assert reason in ai.requests[1]  # the AI is told what was wrong
    assert not state["notes_problem"]

    ai.replies = [bad, bad]
    state = run_review(case())
    assert "written by AI" not in state["memo"]
    assert reason in state["notes_problem"]
    assert "50.52%" in state["memo"]  # the rules do not need the AI


def test_memo_is_written_when_the_ai_is_down(ai):
    ai.replies = [ModelFailed("Ollama is not running."), ModelFailed("Ollama is not running.")]
    state = run_review(case())
    assert "Needs closer review" in state["memo"]
    assert state["notes_problem"] == "Ollama is not running."


def test_ai_is_not_told_the_name(ai):
    ai.replies = [notes("Ask about other income.")]
    run_review(case())
    assert "Test Person" not in ai.requests[0]


def tool_call(name, **arguments):
    return {"role": "assistant", "content": "",
            "tool_calls": [{"function": {"name": name, "arguments": arguments}}]}


LOAN = {"gross_salary": 40000, "existing_emi": 12000, "amount": 100000, "months": 24}


def test_agent_uses_a_tool_and_then_answers(ai):
    ai.replies = [tool_call("check_loan", **LOAN), {"role": "assistant", "content": " Over the limit. "}]
    assert practice.ask("Can he borrow?") == "Over the limit."
    assert "41.77%" in ai.requests[1]  # the tool's result went back to the AI


@pytest.mark.parametrize("call, message", [
    (tool_call("approve_loan", application=1), "there is no tool named approve_loan"),
    (tool_call("check_loan", **LOAN | {"months": 0}), "months"),
    (tool_call("check_loan", amount=5), "gross_salary"),
])
def test_agent_mistakes_go_back_as_text(ai, call, message):
    ai.replies = [call, {"role": "assistant", "content": "Sorry."}]
    assert practice.ask("Approve it") == "Sorry."
    assert message in ai.requests[1]


def test_agent_that_never_finishes_is_stopped(ai):
    ai.replies = [tool_call("check_loan", **LOAN)] * 50
    assert "Stopped after 5 steps" in practice.ask("Can he borrow?")
    assert len(ai.requests) == 5
