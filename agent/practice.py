"""A small agent for practice. Here the AI chooses the next step, unlike in the review workflow.

Run: python -m agent.practice "Can someone who earns 40000 and pays an EMI of 12000 borrow 100000 for 24 months?"

It answers "what if" questions. It cannot see or change any application.
"""
import sys
from decimal import Decimal
from operator import add
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field, ValidationError

from agent.rules import calculate_emi, check_emi
from rag.embed import ModelUnavailable
from rag.model import ModelFailed, chat
from rag.search import search

MAX_STEPS = 5  # an agent that never finishes must be stopped
PROMPT = """You help a loan officer with "what if" questions about loans.

Use check_loan for anything that needs a calculation, and search_policy for what the policy says. Never
calculate yourself or guess a rule. check_loan needs the salary, the existing EMI, the loan amount and the
months. If the officer did not give one of them, do not make it up: ask for it instead of using the tool. Do not say
whether to approve the loan, because the officer decides. Finish with one to three plain sentences, and name
the policy clause that you used."""


class CheckLoan(BaseModel):
    """Calculate the EMI of a new loan and check that all EMIs are at most 40% of salary."""
    gross_salary: Decimal = Field(gt=0, description="Monthly salary in rupees")
    existing_emi: Decimal = Field(ge=0, description="EMIs already paid each month, in rupees")
    amount: Decimal = Field(gt=0, description="New loan in rupees")
    months: int = Field(ge=1, le=360, description="Months to repay the new loan")
    annual_rate: Decimal = Field(Decimal(12), ge=0, le=50, description="Interest in % a year")


class SearchPolicy(BaseModel):
    """Find the loan policy clauses closest to a question."""
    question: str = Field(min_length=3, max_length=300)


def check_loan(loan: CheckLoan) -> str:
    new_emi = calculate_emi(loan.amount, loan.annual_rate, loan.months)
    result = check_emi(loan.gross_salary, loan.existing_emi, new_emi)
    return (f"New EMI: Rs. {new_emi:,.2f}. All EMIs together: {result.input_value} of salary. The limit is 40% "
            f"(clause {result.clause}). {'Within' if result.passed else 'Over'} the limit.")


def search_policy(query: SearchPolicy) -> str:
    return "\n".join(f"{clause.number} {clause.text}" for clause in search(query.question, 3))


# The only things this agent can do. It has no tool that changes anything.
TOOLS = {"check_loan": (CheckLoan, check_loan), "search_policy": (SearchPolicy, search_policy)}


class State(TypedDict):
    messages: Annotated[list[dict], add]  # each step adds to the conversation
    steps: Annotated[int, add]


def think(state: State) -> dict:
    tools = [{"type": "function", "function": {
        "name": name, "description": form.__doc__, "parameters": form.model_json_schema()}}
        for name, (form, _) in TOOLS.items()]
    return {"messages": [chat(state["messages"], tools=tools)], "steps": 1}


def use_tool(name: str, arguments: dict) -> str:
    """Run one tool. A mistake goes back to the AI as text, so that it can correct itself."""
    if name not in TOOLS:
        return f"Error: there is no tool named {name}. Use one of: {', '.join(TOOLS)}."
    form, tool = TOOLS[name]
    try:
        return tool(form.model_validate(arguments))
    except ValidationError as error:
        return "Error: " + "; ".join(f"{e['loc'][0]}: {e['msg']}" for e in error.errors())
    except ModelUnavailable as error:
        return f"Error: {error}"


def act(state: State) -> dict:
    replies = []
    for call in state["messages"][-1]["tool_calls"]:
        name, arguments = call["function"]["name"], call["function"]["arguments"]
        result = use_tool(name, arguments)
        print(f"  tool: {name}({arguments})\n    -> {result}")
        replies.append({"role": "tool", "tool_name": name, "content": result})
    return {"messages": replies}


def next_step(state: State) -> str:
    wants_tool = state["messages"][-1].get("tool_calls")
    return "act" if wants_tool and state["steps"] < MAX_STEPS else END


def build():
    graph = StateGraph(State)
    graph.add_node("think", think)
    graph.add_node("act", act)
    graph.add_edge(START, "think")
    graph.add_conditional_edges("think", next_step, ["act", END])
    graph.add_edge("act", "think")
    return graph.compile()


def ask(question: str) -> str:
    state = build().invoke({"steps": 0, "messages": [
        {"role": "system", "content": PROMPT}, {"role": "user", "content": question}]})
    last = state["messages"][-1]
    if last.get("tool_calls"):
        return f"Stopped after {MAX_STEPS} steps without an answer."
    return last["content"].strip()


if __name__ == "__main__":
    try:
        print(ask(" ".join(sys.argv[1:]) or sys.exit(__doc__)))
    except ModelFailed as error:
        sys.exit(str(error))
