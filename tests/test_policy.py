import json
from pathlib import Path
from types import SimpleNamespace

import anthropic
import httpx2
import numpy as np
import pytest
from sqlalchemy import select

from api import db
from rag import embed, search
from rag.answer import WrittenAnswer, answer
from rag.policy import get_clauses, read_clauses

real_model = pytest.mark.skipif(not (embed.FOLDER / "model.onnx").exists(),
                                reason="ask one question in the app first: it downloads the model")


def test_clauses_keep_all_their_lines():
    clauses = read_clauses("Intro\n## 1. Rules\n1.1 First line\nsecond line.\n\nNew paragraph.\n"
                           "1.2 Next.\n## 2. More\n2.1 Last.")
    assert [(c.number, c.section, c.text) for c in clauses] == [
        ("1.1", "Rules", "First line second line. New paragraph."),
        ("1.2", "Rules", "Next."), ("2.1", "More", "Last.")]


def test_policy_has_the_clauses_that_the_code_and_questions_name():
    numbers = [c.number for c in get_clauses()]
    assert len(numbers) == len(set(numbers))
    questions = json.loads(Path("eval/policy_questions.json").read_text(encoding="utf-8"))
    assert {"2.1", "2.2", "4.1", "4.3", "4.4"} <= set(numbers)
    assert {number for q in questions for number in q["clauses"]} <= set(numbers)


@pytest.fixture
def found(monkeypatch):
    """Search always finds 8.1 to 8.4 and 9.1, without the real model."""
    order = ["8.3", "8.1", "8.2", "8.4", "9.1"]
    scores = np.array([-order.index(c.number) if c.number in order else -99 for c in get_clauses()])
    monkeypatch.setattr(search.search, "__defaults__", (lambda question: scores,))
    return order


@pytest.fixture
def claude(monkeypatch):
    """Stand in for the Claude API. Set reply to an answer, or to an error to raise."""
    fake = SimpleNamespace(reply=None, stop_reason="end_turn", request=None)

    def parse(**request):
        fake.request = request
        if isinstance(fake.reply, Exception):
            raise fake.reply
        return SimpleNamespace(stop_reason=fake.stop_reason, parsed_output=fake.reply)

    client = SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(parse=parse)))
    monkeypatch.setattr("rag.answer.get_client", lambda: client)
    return fake


def test_answer_shows_the_clause_from_our_own_file(found, claude):
    claude.reply = WrittenAnswer(found=True, answer="No, a spouse cannot.", clauses=["8.3"])
    result = answer("Can his wife sign?")
    assert (result.status, result.text) == ("answered", "No, a spouse cannot.")
    assert result.clauses == [c for c in get_clauses() if c.number == "8.3"]
    sent = claude.request["messages"][0]["content"]
    assert "8.3 (Guarantors)" in sent and "Can his wife sign?" in sent
    assert "7.1 " not in sent  # only the clauses that were found


def test_not_found(found, claude):
    claude.reply = WrittenAnswer(found=False, answer="", clauses=[])
    result = answer("What are the opening hours?")
    assert (result.status, result.clauses) == ("not_found", [])


@pytest.mark.parametrize("sources", [[], ["99.9"], ["7.1"], ["8.3", "7.1"]])
def test_answer_without_a_real_source_is_not_shown(found, claude, sources):
    claude.reply = WrittenAnswer(found=True, answer="INVENTED", clauses=sources)
    result = answer("Can his wife sign?")
    assert result.status == "search_only"
    assert "INVENTED" not in result.text
    assert [c.number for c in result.clauses] == found


REQUEST = httpx2.Request("POST", "https://api.anthropic.com")


@pytest.mark.parametrize("error", [
    anthropic.APIConnectionError(request=REQUEST),
    anthropic.AuthenticationError("no", response=httpx2.Response(401, request=REQUEST), body=None),
    anthropic.RateLimitError("no", response=httpx2.Response(429, request=REQUEST), body=None),
    anthropic.InternalServerError("no", response=httpx2.Response(500, request=REQUEST), body=None),
    ValueError("broken JSON"),
])
def test_if_claude_fails_the_clauses_are_still_shown(found, claude, error):
    claude.reply = error
    result = answer("Can his wife sign?")
    assert (result.status, len(result.clauses)) == ("search_only", 5)


@pytest.mark.parametrize("stop_reason", ["refusal", "max_tokens", "schema_enforcement_failed"])
def test_unfinished_answer_is_not_shown(found, claude, stop_reason):
    claude.stop_reason = stop_reason
    claude.reply = WrittenAnswer(found=True, answer="Half an", clauses=["8.3"])
    assert answer("Can his wife sign?").status == "search_only"


def test_ask_endpoint(app_client, sign_in, found):
    body = {"question": "Can Ramesh's wife sign?"}
    assert app_client.post("/policy/ask", json=body).status_code == 401
    assert sign_in("boss", "admin").post("/policy/ask", json=body).status_code == 403
    officer = sign_in("officer1", "officer")
    response = officer.post("/policy/ask", json=body)
    assert response.json()["status"] == "search_only"
    assert response.json()["clauses"][0]["number"] == "8.3"
    assert officer.post("/policy/ask", json={"question": "  a "}).status_code == 422
    assert officer.post("/policy/ask", json={"question": "a" * 301}).status_code == 422
    with db.transaction() as conn:
        log = list(conn.scalars(select(db.audit_log.c.action)))
    assert log[-1] == "asked a policy question (search_only)"
    assert "Ramesh" not in " ".join(log)


def test_no_internet_for_the_search_model(sign_in, monkeypatch, tmp_path):
    def fail(*args, **kwargs):
        raise embed.requests.ConnectionError
    monkeypatch.setattr(embed, "FOLDER", tmp_path)
    monkeypatch.setattr(embed.requests, "get", fail)
    embed.load.cache_clear()
    search.clause_vectors.cache_clear()
    response = sign_in("officer1", "officer").post("/policy/ask", json={"question": "Any fee?"})
    assert response.status_code == 503
    assert "search model" in response.json()["detail"]


def test_changed_download_is_refused(monkeypatch, tmp_path):
    reply = SimpleNamespace(content=b"something else", raise_for_status=lambda: None)
    monkeypatch.setattr(embed, "FOLDER", tmp_path / "model")
    monkeypatch.setattr(embed.requests, "get", lambda *args, **kwargs: reply)
    with pytest.raises(embed.ModelUnavailable):
        embed.download()
    assert not (tmp_path / "model").exists()


@real_model
def test_real_search_finds_meaning_not_just_words():
    assert "9.3" in [c.number for c in search.search("He wants to pay off everything early", 5)]


@real_model
def test_padding_does_not_change_a_vector():
    alone = embed.embed(["late fee"])[0]
    with_long = embed.embed(["late fee", "a much longer text about guarantors and loans"])[0]
    assert np.allclose(alone, with_long, atol=1e-4)
