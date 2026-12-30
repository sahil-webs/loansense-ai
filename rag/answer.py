"""Answer a question from the policy. Claude writes the answer; this code checks its sources."""
from typing import Literal

import anthropic
from pydantic import BaseModel

from rag.policy import Clause
from rag.search import search

MODEL = "claude-opus-5-6"
CLAUSES_SENT = 5

PROMPT = """You help loan officers at a credit society find rules in the society's loan policy.

Answer the question using only the policy clauses in the message. General knowledge about loans does not
count, because this society's rules may differ. If the clauses do not answer the question, set found to
false and leave answer and clauses empty: the officer will then ask a senior, which is better than acting
on a guess. If they answer only part of it, answer that part and say what the policy does not cover.

Write one to three short, plain sentences. In clauses, list the number of every clause the answer relies
on. Never say that a loan is approved or rejected, because only the officer decides that."""


class WrittenAnswer(BaseModel):
    found: bool
    answer: str
    clauses: list[str]


class Answer(BaseModel):
    # search_only: no answer was written, so clauses are only the closest matches
    status: Literal["answered", "not_found", "search_only"]
    text: str
    clauses: list[Clause]


class AnswerFailed(Exception):
    """Claude could not be reached, or its answer could not be trusted."""


def get_client() -> anthropic.Anthropic | None:
    """Return None if this computer has no key or sign-in for the Claude API."""
    client = anthropic.Anthropic(timeout=40, max_retries=1)
    return client if client.api_key or client.auth_token or client.credentials else None


def write_answer(client: anthropic.Anthropic, question: str, clauses: list[Clause]) -> WrittenAnswer:
    policy = "\n".join(f"{c.number} ({c.section}) {c.text}" for c in clauses)
    try:
        response = client.beta.messages.parse(
            model=MODEL,
            max_tokens=4000,
            system=PROMPT,
            messages=[{"role": "user", "content":
                       f"<policy>\n{policy}\n</policy>\n\n<question>\n{question}\n</question>"}],
            output_config={"effort": "low"},
            output_format=WrittenAnswer,
            # If a safety filter wrongly stops a question, another model tries it.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
    except anthropic.AuthenticationError as error:
        raise AnswerFailed("The Claude API key was refused.") from error
    except anthropic.RateLimitError as error:
        raise AnswerFailed("The Claude API is over its limit. Try again later.") from error
    except anthropic.APIConnectionError as error:
        raise AnswerFailed("The Claude API could not be reached.") from error
    except anthropic.APIStatusError as error:
        raise AnswerFailed(f"The Claude API returned error {error.status_code}.") from error
    except ValueError as error:  # the reply was not in the form we asked for
        raise AnswerFailed("The written answer was not usable.") from error
    if response.stop_reason != "end_turn" or response.parsed_output is None:
        raise AnswerFailed("The written answer was not usable.")
    return response.parsed_output


def answer(question: str) -> Answer:
    clauses = search(question, CLAUSES_SENT)
    client = get_client()
    if client is None:
        return Answer(status="search_only", clauses=clauses,
                      text="Written answers are off. These are the closest clauses.")
    try:
        written = write_answer(client, question, clauses)
        if not written.found:
            return Answer(status="not_found", text="The policy does not seem to answer this. "
                          "Ask a senior officer.", clauses=[])
        # An answer must name a source, and only one that we sent. The officer is then shown that
        # clause from our own file, so Claude cannot change the wording of a rule.
        sources = [c for c in clauses if c.number in written.clauses]
        if not written.answer.strip() or not sources or len(sources) != len(set(written.clauses)):
            raise AnswerFailed("The written answer did not name its source correctly.")
    except AnswerFailed as error:
        return Answer(status="search_only", clauses=clauses,
                      text=f"{error} These are the closest clauses.")
    return Answer(status="answered", text=written.answer.strip(), clauses=sources)
