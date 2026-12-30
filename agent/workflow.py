"""The review workflow: fixed steps in a LangGraph graph.

    check documents -> check values -> run rules -> explain flags -> check notes -> write memo
         | missing        | unclear        | no flags       ^______________|              ^
         v                v                |                 one more try                 |
        stop             stop              +----------------------------------------------+

The rules are plain code. The AI only explains flags, and the memo is written even without it. The graph
never decides: it ends with a memo, and a separate request from the officer records the decision.
"""
import re
from dataclasses import dataclass
from decimal import Decimal
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, ValidationError

from agent.memo import write_memo
from agent.rules import RuleResult, calculate_emi, check_emi, check_overdue, check_score
from dl.credit_report import NO_HISTORY
from rag.model import ModelFailed, chat
from rag.policy import get_clauses

TRIES = 2
PROMPT = """You help a loan officer at a credit society. Plain code has checked a loan application, and some
results need attention. The results are final, so do not ask the officer to verify them again.

For each result, write one short, plain sentence: what was found, and what the officer could ask the applicant
or look at next. Use only the result and its policy clause. Do not use any number that is not there. The
officer alone decides about the loan, so do not say or suggest whether to give it."""
# Said in full: told only "needs closer review", the model asked the officer to check the limit again.
MEANING = {False: "The application does not meet this", None: "This cannot be judged"}


@dataclass(frozen=True)
class Case:
    """What the workflow needs to know about one application."""
    applicant_name: str
    amount: Decimal
    annual_rate: Decimal
    months: int
    missing: tuple[str, ...]  # required documents that are not there
    unchecked: tuple[str, ...]  # values that the officer must check first
    values: dict[str, str | None]


class State(TypedDict, total=False):
    case: Case
    problem: str  # why the review stopped, for the officer
    new_emi: Decimal
    results: list[RuleResult]
    tries: int
    notes: list[str]
    notes_problem: str  # why the last notes were not used
    memo: str


class Notes(BaseModel):
    notes: list[str]


def check_documents(state: State) -> State:
    missing = state["case"].missing
    return {"problem": f"Missing: {', '.join(missing)}."} if missing else {}


def check_values(state: State) -> State:
    case = state["case"]
    if case.unchecked:
        return {"problem": f"Check and save these values first: {', '.join(case.unchecked)}."}
    if Decimal(case.values["gross_salary"]) == 0:
        return {"problem": "Gross salary must be more than zero. Please correct it."}
    return {}


def run_rules(state: State) -> State:
    case = state["case"]
    score = case.values["credit_score"]
    new_emi = calculate_emi(case.amount, case.annual_rate, case.months)
    return {"new_emi": new_emi, "results": [
        check_emi(Decimal(case.values["gross_salary"]), Decimal(case.values["existing_emi"]), new_emi),
        check_score(None if score == NO_HISTORY else int(score)),
        check_overdue(Decimal(case.values["overdue"])),
    ]}


def get_flags(state: State) -> list[RuleResult]:
    return [result for result in state["results"] if not result.passed]


def describe_flags(state: State) -> str:
    """All that the AI is told. No name and no text from a document, so instructions hidden in a
    document cannot reach it."""
    clauses = {clause.number: clause.text for clause in get_clauses()}
    return "\n".join(
        f"Requirement: {flag.rule}.\nResult: {flag.input_value}. {MEANING[flag.passed]}.\n"
        f"Policy clause {flag.clause}: {clauses[flag.clause]}" for flag in get_flags(state))


def explain_flags(state: State) -> State:
    tries = state.get("tries", 0) + 1
    messages = [{"role": "system", "content": PROMPT},
                {"role": "user", "content": describe_flags(state)}]
    if problem := state.get("notes_problem"):
        # Say what was wrong. The same request would only get the same reply.
        messages[1]["content"] += f"\n\nYour last notes could not be used. {problem} Write them again."
    form = Notes.model_json_schema()
    form["properties"]["notes"] |= {"minItems": len(get_flags(state)), "maxItems": len(get_flags(state))}
    try:
        reply = chat(messages, format=form)
        return {"tries": tries, "notes": Notes.model_validate_json(reply["content"]).notes}
    except ModelFailed as error:
        return {"tries": tries, "notes": [], "notes_problem": str(error)}
    except (KeyError, ValidationError):
        return {"tries": tries, "notes": [], "notes_problem": "They were not in the right form."}


def numbers(text: str) -> set[Decimal]:
    return {Decimal(n) for n in re.findall(r"\d+(?:\.\d+)?", text.replace(",", ""))}


def check_notes(state: State) -> State:
    """Plain code decides whether the officer may see what the AI wrote."""
    notes = state["notes"]
    if not notes:
        return {}
    text = " ".join(notes)
    if len(notes) != len(get_flags(state)) or not all(note.strip() for note in notes):
        problem = "There must be one note for each check."
    elif invented := numbers(text) - numbers(describe_flags(state)):
        problem = f"They contain a number that is not in the checks: {min(invented)}."
    elif word := re.search(r"\b(approv|reject|refus|declin|den(y|ied)|grant)\w*", text, re.IGNORECASE):
        problem = f"Do not use the word '{word[0]}', because only the officer decides."
    else:
        return {"notes_problem": ""}
    return {"notes": [], "notes_problem": problem}


def finish_memo(state: State) -> State:
    case, values = state["case"], state["case"].values
    return {"memo": write_memo(
        case.applicant_name, case.amount, case.annual_rate, case.months,
        Decimal(values["gross_salary"]), Decimal(values["loan_emi"]), Decimal(values["report_emi"]),
        Decimal(values["existing_emi"]), state["new_emi"], state["results"], state.get("notes", []))}


def unless_stopped(next_step: str):
    return lambda state: END if state.get("problem") else next_step


def after_rules(state: State) -> str:
    return "explain_flags" if get_flags(state) else "write_memo"


def after_notes(state: State) -> str:
    return "explain_flags" if not state["notes"] and state["tries"] < TRIES else "write_memo"


def build():
    graph = StateGraph(State)
    graph.add_node("check_documents", check_documents)
    graph.add_node("check_values", check_values)
    graph.add_node("run_rules", run_rules)
    graph.add_node("explain_flags", explain_flags)
    graph.add_node("check_notes", check_notes)
    graph.add_node("write_memo", finish_memo)
    graph.add_edge(START, "check_documents")
    graph.add_conditional_edges("check_documents", unless_stopped("check_values"), ["check_values", END])
    graph.add_conditional_edges("check_values", unless_stopped("run_rules"), ["run_rules", END])
    graph.add_conditional_edges("run_rules", after_rules, ["explain_flags", "write_memo"])
    graph.add_edge("explain_flags", "check_notes")
    graph.add_conditional_edges("check_notes", after_notes, ["explain_flags", "write_memo"])
    graph.add_edge("write_memo", END)
    return graph.compile()


workflow = build()


def run_review(case: Case) -> State:
    return workflow.invoke({"case": case})
