"""Answer a question from the policy. A free model on this computer writes it; code checks its sources."""
from typing import Literal

from pydantic import BaseModel, ValidationError

from rag.model import ModelFailed, chat
from rag.policy import Clause
from rag.search import search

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


def write_answer(question: str, clauses: list[Clause], earlier: str | None = None) -> WrittenAnswer:
    policy = "\n".join(f"{c.number} ({c.section}) {c.text}" for c in clauses)
    # The model can only write JSON that fits this, and can only name clauses that we sent.
    form = WrittenAnswer.model_json_schema()
    form["properties"]["clauses"]["items"]["enum"] = [c.number for c in clauses]
    before = f"<earlier_question>\n{earlier}\n</earlier_question>\n\n" if earlier else ""
    reply = chat([
        {"role": "system", "content": PROMPT},
        {"role": "user", "content":
            f"<policy>\n{policy}\n</policy>\n\n{before}<question>\n{question}\n</question>"},
    ], format=form)
    try:
        return WrittenAnswer.model_validate_json(reply["content"])
    except (KeyError, ValidationError) as error:
        raise ModelFailed("The written answer was not usable.") from error


def find_clauses(question: str, earlier: str | None) -> list[Clause]:
    if not earlier:
        return search(question, CLAUSES_SENT)
    # "And for his brother?" only makes sense with the question before it. "Is there a fee?" is clear alone.
    both = search(question, 3) + search(f"{earlier} {question}", 3)
    return list({clause.number: clause for clause in both}.values())[:CLAUSES_SENT]


def answer(question: str, earlier: str | None = None) -> Answer:
    """earlier: the question before this one in a chat, if any."""
    clauses = find_clauses(question, earlier)
    try:
        written = write_answer(question, clauses, earlier)
        if not written.clauses:
            return Answer(status="not_found", clauses=clauses,
                          text="The policy does not seem to answer this. Ask a senior officer. "
                               "These are the closest clauses.")
        # An answer must name a source, and only one that we sent. The officer is then shown that
        # clause from our own file, so the model cannot change the wording of a rule.
        sources = [c for c in clauses if c.number in written.clauses]
        if not written.answer.strip() or not sources or len(sources) != len(set(written.clauses)):
            raise ModelFailed("The written answer did not name its source correctly.")
    except ModelFailed as error:
        return Answer(status="search_only", clauses=clauses,
                      text=f"{error} These are the closest clauses.")
    return Answer(status="answered", text=written.answer.strip(), clauses=sources)
