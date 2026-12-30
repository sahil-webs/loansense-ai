"""The chatbot, Sikka.

Plain code sorts each message and reads its numbers. Small models were tried for this first, and often got it
wrong. Loans are then checked by the policy rules, and policy questions are answered from the clauses by the AI.
"""
import re
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel

from agent.rules import EMI_LIMIT, calculate_emi, check_emi, grouped, largest_loan
from rag.answer import answer
from rag.policy import Clause

USUAL_RATE = Decimal(12)
HELLO = ("Hello! Ask me about the loan policy, or give me a salary and a loan and I will check whether it fits. "
         "I cannot see any application, and I never decide about a loan.")
ASK = "To check this loan I also need "
NEEDED = {"salary": "the monthly salary", "existing_emi": "the EMIs paid now (0 if none)",
          "amount": "the loan amount", "months": "the number of months"}
WORDS = {  # what a number is about
    "salary": r"earn\w*|salary|income|makes",
    "existing_emi": r"emis?|instal\w*",
    "amount": r"borrow\w*|loans?|lend|take|takes|wants?|needs?",
}
SMALL_TALK = (r"\W*(hi|hello|hey|namaste|namaskar|thanks?|thank you|ok|okay|bye|good (morning|afternoon|evening))\b"
              r"[^?\d]{0,25}$")
NO_LOANS = r"\b(no|not any|without any|zero|nil|0) (other |existing |current )?(loans?|emis?)\b"
# "What is the EMI of 1 lakh": here EMI is the question, and not what the applicant pays now.
ASKS_EMI = r"\b(what|how much|calculate|find|tell)\b[^\d?]*?\bemi\b"
ABOUT_POLICY = (r"\b(fees?|charges?|penalt\w*|guarantors?|documents?|policy|rules?|clause|gold|age|allowed|maximum|"
                r"minimum|insurance)\b")
NUMBER = r"(\d+(?:\.\d+)?)\s*(%|lakhs?|lacs?|crores?|cr|k|thousand|months?|years?|yrs?|percent)?(?![a-z\d])"
TIMES = {"l": 100000, "c": 10000000, "k": 1000, "t": 1000}


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class EmiResult(BaseModel):
    salary: Decimal
    existing_emi: Decimal
    new_emi: Decimal
    share: Decimal  # % of salary
    limit: Decimal
    largest_loan: Decimal


class Reply(BaseModel):
    text: str
    by_ai: bool = False
    clauses: list[Clause] = []
    emi: EmiResult | None = None


def last_word(text: str) -> str | None:
    """What the last telling word in this text is about."""
    found = [(match.end(), name) for name, words in WORDS.items()
             for match in re.finditer(rf"\b(?:{words})\b", text)]
    return max(found)[1] if found else None


def first_word(text: str) -> str | None:
    found = [(match.start(), name) for name, words in WORDS.items()
             for match in re.finditer(rf"\b(?:{words})\b", text)]
    return min(found)[1] if found else None


def read_loan(text: str, asked: list[str] = ()) -> dict[str, Decimal]:
    """Read the loan details in one message. asked: what the chatbot had just asked for, in order."""
    text = re.sub(r"(?<=\d),(?=\d)", "", text.lower())
    details, start = {}, 0  # start: where the words begin that no number has used yet
    if re.search(NO_LOANS, text):
        details["existing_emi"] = Decimal(0)
        text = re.sub(NO_LOANS, " ", text)
    asks_emi = re.search(ASKS_EMI, text)
    text = re.sub(ASKS_EMI, " ", text)
    matches = list(re.finditer(NUMBER, text))
    for i, match in enumerate(matches):
        value, unit = Decimal(match[1]), match[2] or ""
        if unit in ("%", "percent"):
            details["annual_rate"] = value
        elif unit.startswith(("month", "y")):
            details["months"] = value * 12 if unit.startswith("y") else value
        else:
            value *= TIMES.get(unit[:1], 1)
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            after = text[match.end():end]
            # "salary 40000" and "40000 salary" are both common, so look on the left first.
            name = last_word(text[start:match.start()])
            start = match.end()
            if name is None and (name := first_word(after)):
                start += re.search(rf"\b(?:{WORDS[name]})\b", after).end()
            if name is None:  # only a number, as a reply to our question
                name = next((n for n in asked if n not in details), "amount" if asks_emi else None)
            if name:
                details[name] = value
    return details


def check_loan(salary, existing_emi, amount, annual_rate, months) -> EmiResult:
    new_emi = calculate_emi(amount, annual_rate, months)
    share = check_emi(salary, existing_emi, new_emi).input_value.rstrip("%")
    return EmiResult(salary=salary, existing_emi=existing_emi, new_emi=new_emi, share=share, limit=int(EMI_LIMIT * 100),
                     largest_loan=largest_loan(salary, existing_emi, annual_rate, months))


def reply_about_loan(details: dict[str, Decimal]) -> Reply:
    if missing := [name for name in NEEDED if name not in details]:
        return Reply(text=f"{ASK}{', '.join(NEEDED[name] for name in missing)}.")
    salary, existing, amount, months = (details[name] for name in NEEDED)
    rate = details.get("annual_rate", USUAL_RATE)
    if not (0 < salary <= 10**9 and existing <= 10**9 and 0 < amount <= 10**9 and 1 <= months <= 360
            and months % 1 == 0 and rate <= 50):
        return Reply(text="I cannot use these numbers. The salary and loan must be more than zero, the time "
                          "1 to 360 months, and the interest at most 50% a year.")
    result = check_loan(salary, existing, amount, rate, int(months))
    rate_text = f"{rate:g}% a year" + ("" if "annual_rate" in details else " (you gave no rate, so I used this)")
    over = result.share > result.limit
    text = (f"The EMI is Rs. {grouped(result.new_emi)} for a loan of Rs. {grouped(amount)} over {months:g} months "
            f"at {rate_text}. With a salary of Rs. {grouped(salary)} and Rs. {grouped(existing)} of EMIs now, "
            f"all EMIs together are {result.share}% of salary, "
            f"{'over' if over else 'within'} the {result.limit}% limit (clause 4.1).")
    if over:
        text += (f" The largest loan that fits is about Rs. {grouped(result.largest_loan)}."
                 if result.largest_loan else " The EMIs paid now already use up the limit.")
    return Reply(text=text, emi=result)


def reply(turns: list[Turn]) -> Reply:
    details, new, asked = {}, {}, []
    for turn in turns:
        if turn.role == "assistant":
            asked = [n for n in NEEDED if NEEDED[n] in turn.content] if turn.content.startswith(ASK) else []
        else:
            new = read_loan(turn.content, asked)
            details |= new
    last = turns[-1].content
    if re.match(SMALL_TALK, last, re.IGNORECASE):
        return Reply(text=HELLO)
    about_loan = new and (len(details) > 1 or re.search(r"\bemis?\b", last, re.IGNORECASE))
    if about_loan and not re.search(ABOUT_POLICY, last, re.IGNORECASE):
        return reply_about_loan(details)

    earlier = [turn.content for turn in turns[:-1] if turn.role == "user"]
    found = answer(last, earlier[-1] if earlier else None)
    return Reply(text=found.text, by_ai=found.status == "answered", clauses=found.clauses)
