"""The chatbot, the policy it answers from, and the loan calculator."""
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, StringConstraints

from api import db
from api.auth import Officer
from rag.chat import EmiResult, Reply, Turn, check_loan, reply
from rag.embed import ModelUnavailable
from rag.policy import Clause, get_clauses

router = APIRouter()
Rupees = Annotated[Decimal, Field(ge=0, le=10**9, decimal_places=2)]


class Message(Turn):
    content: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=3000)]


class Conversation(BaseModel):
    messages: Annotated[list[Message], Field(min_length=1, max_length=20)]


class Loan(BaseModel):
    salary: Annotated[Rupees, Field(gt=0)]
    existing_emi: Rupees
    amount: Annotated[Rupees, Field(gt=0)]
    annual_rate: Annotated[Decimal, Field(ge=0, le=50, decimal_places=2)]
    months: Annotated[int, Field(ge=1, le=360)]


@router.post("/chat")
def chat(body: Conversation, officer: Officer) -> Reply:
    if body.messages[-1].role != "user" or len(body.messages[-1].content) > 300:
        raise HTTPException(422, "Send a question of at most 300 characters.")
    try:
        result = reply(body.messages)
    except ModelUnavailable as error:
        raise HTTPException(503, str(error))
    with db.transaction() as conn:
        # Not the question itself: an officer may have typed a person's details in it.
        db.log(conn, officer.id, "used the chatbot")
    return result


@router.get("/policy")
def policy(_: Officer) -> list[Clause]:
    return get_clauses()


@router.post("/emi-check")
def emi_check(loan: Loan) -> EmiResult:
    """Open to everyone: it is only arithmetic, and nothing is stored."""
    return check_loan(loan.salary, loan.existing_emi, loan.amount, loan.annual_rate, loan.months)
