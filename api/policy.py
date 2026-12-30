"""Questions about the loan policy."""
from typing import Annotated

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, StringConstraints

from api import db
from api.auth import Officer
from rag.answer import Answer, answer
from rag.embed import ModelUnavailable

router = APIRouter()


class Question(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=300)]


@router.post("/policy/ask")
def ask(body: Question, officer: Officer) -> Answer:
    try:
        result = answer(body.question)
    except ModelUnavailable as error:
        raise HTTPException(503, str(error))
    with db.transaction() as conn:
        # Not the question itself: an officer may have typed a person's details in it.
        db.log(conn, officer.id, f"asked a policy question ({result.status})")
    return result
