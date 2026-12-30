"""Pieces of the screen that Streamlit does not have. They only build HTML.

Names and text from documents are escaped, so they can never add anything to the page.
"""
from decimal import Decimal
from html import escape
from pathlib import Path

import streamlit as st

from agent.rules import EMI_LIMIT, grouped

STATUS = {
    "new": ("Needs documents", "wait"),
    "extracted": ("Check values", "wait"),
    "reviewed": ("Ready to decide", "ready"),
    "approved": ("Approved", "good"),
    "rejected": ("Rejected", "closed"),
}
STEPS = ["Documents", "Values", "Review", "Decision"]
STEP_OF = {"new": 0, "extracted": 1, "reviewed": 3, "approved": 4, "rejected": 4}


def load_style() -> None:
    st.html(Path(__file__).with_name("style.css"))


def rupees(amount) -> str:
    return "₹" + grouped(Decimal(amount)).removesuffix(".00")


def tag(status: str) -> str:
    text, kind = STATUS[status]
    return f'<span class="tag {kind}">{text}</span>'


def value_row(columns, label: str, value: str, source: str) -> None:
    label_column, value_column, source_column = columns
    label_column.html(escape(label))
    value_column.html(f"<b>{escape(value)}</b>")
    source_column.html(f'<span class="soft">{escape(source)}</span>')


def signed_in(user: dict) -> None:
    st.html(f'<p class="side-note">Signed in as <b>{escape(user["username"])}</b>, {user["role"]}</p>')


def heading(title: str, text: str = "") -> None:
    st.html(f'<div class="heading"><h1>{escape(title)}</h1><p>{escape(text)}</p></div>')


def figures(items: list[tuple[str, str]]) -> None:
    cells = "".join(f"<div><dt>{escape(name)}</dt><dd>{escape(value)}</dd></div>" for name, value in items)
    st.html(f'<dl class="figures">{cells}</dl>')


def steps(status: str) -> None:
    now = STEP_OF[status]
    items = "".join(
        f'<li class="{"done" if i < now else "now" if i == now else ""}">{name}</li>'
        for i, name in enumerate(STEPS))
    st.html(f'<ol class="steps">{items}</ol>')


def salary_bar(salary: Decimal, existing: Decimal, new: Decimal) -> None:
    """Show the EMIs as a part of salary, with the policy limit marked."""
    share = (existing + new) / salary * 100
    limit = EMI_LIMIT * 100
    full = max(share * Decimal("1.1"), Decimal(60))  # what the whole width stands for, in % of salary

    def width(part) -> str:
        return f"{part / full * 100:.2f}%"
    st.html(f"""
<figure class="bar">
  <div class="limit" style="left:{width(limit)}"><span>Limit {limit:.0f}%: {rupees(salary * EMI_LIMIT)}</span></div>
  <div class="track">
    <div class="old" style="width:{width(existing / salary * 100)}"></div>
    <div class="new" style="width:{width(new / salary * 100)}"></div>
  </div>
  <figcaption>
    <span><i class="old"></i>EMIs now {rupees(existing)}</span>
    <span><i class="new"></i>This loan {rupees(new)}</span>
    <span>Salary {rupees(salary)}</span>
  </figcaption>
</figure>""")


def rules(results: list[dict]) -> None:
    kinds = {True: ("OK", "good"), False: ("Needs closer review", "wait"), None: ("Officer to judge", "ready")}
    rows = "".join(
        f'<li><strong>{escape(r["input_value"].replace("Rs. ", "₹").replace(".00 ", " "))}</strong>'
        f'<span>{escape(r["rule"])}<small>Policy clause {escape(r["clause"])}</small></span>'
        f'<span class="tag {kinds[r["passed"]][1]}">{kinds[r["passed"]][0]}</span></li>' for r in results)
    st.html(f'<ul class="rules">{rows}</ul>')


def report_loans(loans: list[dict]) -> None:
    rows = "".join(
        f'<tr class="{"" if loan["active"] else "old"}"><td>{escape(loan["lender"])}</td>'
        f'<td>{escape(loan["kind"])}</td><td>{"Active" if loan["active"] else "Closed"}</td>'
        f'<td>{rupees(loan["emi"])}</td><td>{rupees(loan["overdue"])}</td></tr>' for loan in loans)
    st.html('<div class="scroll"><table class="loans"><thead><tr><th>Lender</th><th>Type</th><th>Status</th>'
            f'<th>EMI</th><th>Overdue</th></tr></thead><tbody>{rows}</tbody></table></div>')


def welcome() -> None:
    """The picture on the sign-in page: the two documents that this app compares."""
    def paper(title, lines):
        rows = "".join(f"<div><dt>{name}</dt><dd>{value}</dd></div>" for name, value in lines)
        return f'<div class="paper"><b>{title}</b><dl>{rows}</dl></div>'
    slip = paper("Salary slip", [
        ("Basic pay", "₹28,000"), ("Allowances", "₹12,000"), ("Gross salary", "₹40,000"),
        ("Loan EMI", "₹12,000")])
    report = paper("Credit report", [
        ("Score", "735"), ("Society loan", "₹12,000"), ("Bike loan", "₹3,500"),
        ("Active EMIs", "₹15,500")])
    st.html(f"""
<section class="welcome">
  <p class="brand">LoanSense</p>
  <div class="papers">{slip}{report}</div>
  <div><h2>The slip says ₹12,000. The credit report says ₹15,500.</h2>
  <p>LoanSense reads both, checks the society's policy, and leaves the decision to the loan officer.</p></div>
</section>""")
