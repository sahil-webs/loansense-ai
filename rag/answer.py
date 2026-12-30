"""Answer a question from the policy. A free model on this computer writes it; code checks its sources."""
import os
from typing import Literal

import requests
from pydantic import BaseModel, ValidationError

from rag.policy import Clause
from rag.search import search

OLLAMA = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
MODEL = os.environ.get("LOANSENSE_MODEL", "qwen3.5:4b")
CLAUSES_SENT = 5

PROMPT = """You help loan officers at a credit society find rules in the society's loan policy.

Answer the question using only the policy clauses in the message. General knowledge about loans does not
count, because this society's rules may differ.

In answer, write one or two short, plain sentences. If the clauses do not deal with what was asked, even if
some are on a similar subject, say that the policy does not cover it. The officer will then ask a senior, which
is better than acting on a guess.

In clauses, list the number of every clause that your answer relies on. An answer of no relies on a clause too.
Leave clauses empty only if the policy does not cover the question."""


class WrittenAnswer(BaseModel):
    # The order matters: a small model must work out its answer before it can say what it relied on.
    # With clauses first, the models that were tried often left them empty beside a correct answer.
    answer: str
    clauses: list[str]


class Answer(BaseModel):
    # For answered, clauses are the sources. Otherwise they are only the closest matches.
    status: Literal["answered", "not_found", "search_only"]
    text: str
    clauses: list[Clause]


class AnswerFailed(Exception):
    """The model could not be used, or its answer could not be trusted."""


def write_answer(question: str, clauses: list[Clause]) -> WrittenAnswer:
    policy = "\n".join(f"{c.number} ({c.section}) {c.text}" for c in clauses)
    # The model can only write JSON that fits this, and can only name clauses that we sent.
    form = WrittenAnswer.model_json_schema()
    form["properties"]["clauses"]["items"]["enum"] = [c.number for c in clauses]
    try:
        response = requests.post(f"{OLLAMA}/api/chat", timeout=150, json={
            "model": MODEL,
            "messages": [
                {"role": "system", "content": PROMPT},
                {"role": "user", "content":
                    f"<policy>\n{policy}\n</policy>\n\n<question>\n{question}\n</question>"}],
            "format": form,
            "think": False,
            "stream": False,
            # temperature 0: the same question gets the same answer.
            "options": {"temperature": 0, "num_ctx": 4096, "num_predict": 300},
        })
    except requests.Timeout as error:
        raise AnswerFailed("The AI model took too long.") from error
    except requests.RequestException as error:
        raise AnswerFailed("Ollama is not running, so no answer was written.") from error
    if response.status_code == 404:
        raise AnswerFailed(f"The AI model is missing. Run: ollama pull {MODEL}")
    try:
        response.raise_for_status()
        return WrittenAnswer.model_validate_json(response.json()["message"]["content"])
    except (requests.RequestException, KeyError, ValidationError) as error:
        raise AnswerFailed("The written answer was not usable.") from error


def answer(question: str) -> Answer:
    clauses = search(question, CLAUSES_SENT)
    try:
        written = write_answer(question, clauses)
        if not written.clauses:
            return Answer(status="not_found", clauses=clauses,
                          text="The policy does not seem to answer this. Ask a senior officer. "
                               "These are the closest clauses.")
        # An answer must name a source, and only one that we sent. The officer is then shown that
        # clause from our own file, so the model cannot change the wording of a rule.
        sources = [c for c in clauses if c.number in written.clauses]
        if not written.answer.strip() or not sources or len(sources) != len(set(written.clauses)):
            raise AnswerFailed("The written answer did not name its source correctly.")
    except AnswerFailed as error:
        return Answer(status="search_only", clauses=clauses,
                      text=f"{error} These are the closest clauses.")
    return Answer(status="answered", text=written.answer.strip(), clauses=sources)
