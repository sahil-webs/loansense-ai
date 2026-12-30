"""Loan applications: create, upload, correct, review, decide. Officers only."""
import uuid
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field, StringConstraints, TypeAdapter, ValidationError
from sqlalchemy import func, select

from agent.rules import calculate_emi
from agent.workflow import Case, run_review
from api import db
from api.auth import Officer
from api.db import (
    applications, decisions, documents, fields, memos, report_loans, rule_results, users,
)
from dl.credit_report import (
    HIGHEST_SCORE, LOWEST_SCORE, NO_HISTORY, is_credit_report, read_credit_report,
)
from dl.extract import FILE_TYPES, UnreadableDocument, read_rows
from dl.fields import Found, extract_fields, letters
from dl.page_type import SALARY_SLIP, page_type

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # phone photos are often 3 to 8 MB
CREDIT_REPORT = "credit_report"
REQUIRED = {SALARY_SLIP: "salary slip (policy clause 2.1)",
            CREDIT_REPORT: "credit report (policy clause 2.2)"}
# Below this, the officer must check the value first. A starting guess: tune it on real mistakes.
MIN_CONFIDENCE = 0.90

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=500)]
Money = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]

router = APIRouter()


class NewApplication(BaseModel):
    applicant_name: Text
    amount: Annotated[Money, Field(gt=0)]
    annual_rate: Annotated[Decimal, Field(ge=0, le=50, decimal_places=2)]
    months: Annotated[int, Field(ge=1, le=360)]


class Correction(BaseModel):
    value: Annotated[str, StringConstraints(strip_whitespace=True, max_length=20)]


class Decision(BaseModel):
    decision: Literal["approved", "rejected"]
    reason: Reason


def hundredths(number: int) -> Decimal:
    """Turn stored paise into rupees, or rate points into a percentage."""
    return Decimal(number).scaleb(-2)


def get_application(conn, application_id: int, lock: bool = False):
    query = select(applications).where(applications.c.id == application_id)
    row = conn.execute(query.with_for_update() if lock else query).one_or_none()
    if row is None:
        raise HTTPException(404, "Application not found.")
    return row


def get_open_application(conn, application_id: int):
    """Fetch an application to change it. Anyone else changing it waits until we finish."""
    row = get_application(conn, application_id, lock=True)
    if row.status in ("approved", "rejected"):
        raise HTTPException(409, "This application has already been decided.")
    return row


def get_fields(conn, application_id: int) -> list[dict]:
    rows = conn.execute(
        select(fields.c.id, fields.c.name, fields.c.original_value, fields.c.confidence,
               func.coalesce(fields.c.corrected_value, fields.c.original_value).label("value"),
               users.c.username.label("corrected_by"))
        .join(documents, documents.c.id == fields.c.document_id)
        .outerjoin(users, users.c.id == fields.c.corrected_by)
        .where(documents.c.application_id == application_id).order_by(fields.c.id))
    return [dict(row._mapping) | {"needs_check": needs_check(row)} for row in rows]


def get_document_types(conn, application_id: int) -> list[str]:
    return list(conn.scalars(select(documents.c.type)
                             .where(documents.c.application_id == application_id)))


def get_report_loans(conn, application_id: int) -> list[dict]:
    rows = conn.execute(
        select(report_loans).join(documents, documents.c.id == report_loans.c.document_id)
        .where(documents.c.application_id == application_id).order_by(report_loans.c.id))
    return [{"lender": row.lender, "kind": row.kind, "active": row.active,
             "emi": str(hundredths(row.emi_paise)), "overdue": str(hundredths(row.overdue_paise))}
            for row in rows]


def needs_check(field) -> bool:
    """True until the officer saves a value that was missing or that OCR was unsure about."""
    if field.corrected_by:
        return False
    if field.value is None:
        return True
    return field.confidence is not None and field.confidence < MIN_CONFIDENCE


def set_status(conn, application_id: int, status: str) -> None:
    conn.execute(applications.update().where(applications.c.id == application_id)
                 .values(status=status))


def describe(conn, application_id: int) -> dict:
    """Everything the officer's screen needs about one application."""
    application = get_application(conn, application_id)
    result = {
        "id": application.id,
        "applicant_name": application.applicant_name,
        "amount": str(hundredths(application.amount_paise)),
        "annual_rate": str(hundredths(application.rate_points)),
        "months": application.months,
        "new_emi": str(calculate_emi(hundredths(application.amount_paise),
                                     hundredths(application.rate_points), application.months)),
        "status": application.status,
        "documents": get_document_types(conn, application_id),
        "report_loans": get_report_loans(conn, application_id),
        "fields": get_fields(conn, application_id),
        "rule_results": [],
        "memo": None,
        "decision": None,
    }
    # After a correction the old results are out of date, so they are hidden until re-review.
    if application.status in ("reviewed", "approved", "rejected"):
        rules = conn.execute(
            select(rule_results.c.rule, rule_results.c.input_value, rule_results.c.passed,
                   rule_results.c.clause).where(rule_results.c.application_id == application_id)
            .order_by(rule_results.c.id))
        result["rule_results"] = [dict(row._mapping) for row in rules]
        memo = conn.execute(select(memos.c.text, memos.c.version)
                            .where(memos.c.application_id == application_id)
                            .order_by(memos.c.version.desc()).limit(1)).one()
        result["memo"] = dict(memo._mapping)
    decision = conn.execute(
        select(users.c.username.label("officer"), decisions.c.decision, decisions.c.reason,
               decisions.c.time)
        .join(users, users.c.id == decisions.c.officer_id)
        .where(decisions.c.application_id == application_id)).one_or_none()
    if decision:
        result["decision"] = dict(decision._mapping)
    return result


@router.post("/applications", status_code=201)
def create_application(body: NewApplication, officer: Officer):
    with db.transaction() as conn:
        application_id = conn.execute(applications.insert().values(
            applicant_name=body.applicant_name,
            amount_paise=int(body.amount * 100),
            rate_points=int(body.annual_rate * 100),
            months=body.months,
            status="new",
            created_by=officer.id,
        )).inserted_primary_key[0]
        db.log(conn, officer.id, "created application", application_id)
        return describe(conn, application_id)


@router.get("/applications")
def list_applications(_: Officer):
    """The newest applications first."""
    with db.transaction() as conn:
        rows = conn.execute(select(applications).order_by(applications.c.id.desc()).limit(200)).all()
    return [{"id": row.id, "applicant_name": row.applicant_name, "status": row.status,
             "amount": str(hundredths(row.amount_paise)), "months": row.months} for row in rows]


@router.get("/applications/{application_id}")
def read_application(application_id: int, _: Officer):
    with db.transaction() as conn:
        return describe(conn, application_id)


def read_upload(file: UploadFile) -> tuple[str, bytes, list]:
    """Check the file and read its text. This can take seconds, so do it before a transaction."""
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in FILE_TYPES:
        raise HTTPException(415, "Upload a PDF, PNG, JPG or text file.")
    content = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "The file is larger than 10 MB.")
    try:
        return suffix, content, read_rows(suffix, content)
    except UnreadableDocument as error:
        raise HTTPException(422, str(error))


def save_document(conn, application_id: int, kind: str, suffix: str, content: bytes, found) -> int:
    """Store the file and the values read from it. The caller holds the application's lock."""
    if kind in get_document_types(conn, application_id):
        raise HTTPException(409, f"This application already has a {kind.replace('_', ' ')}.")
    # Use our own file name: an uploaded name could point outside the folder.
    file_name = f"{uuid.uuid4()}{suffix}"
    (db.storage_dir() / "uploads" / file_name).write_bytes(content)
    document_id = conn.execute(documents.insert().values(
        application_id=application_id, type=kind, file_name=file_name)).inserted_primary_key[0]
    conn.execute(fields.insert(), [
        {"document_id": document_id, "name": name, "confidence": value.confidence,
         "original_value": None if value.value is None else str(value.value)}
        for name, value in found.items()
    ])
    return document_id


def finish_upload(conn, application_id: int) -> None:
    if set(get_document_types(conn, application_id)) == set(REQUIRED):
        compare_emis(conn, application_id)
        set_status(conn, application_id, "extracted")


def compare_emis(conn, application_id: int) -> None:
    """Fill in the total existing EMI if both documents agree. If not, the officer must.

    We cannot work it out: a loan on the slip may or may not be one of those in the report.
    """
    rows = {row["name"]: row for row in get_fields(conn, application_id)}
    slip, report = rows["loan_emi"]["value"], rows["report_emi"]["value"]
    agree = None not in (slip, report) and Decimal(slip) == Decimal(report)
    conn.execute(fields.update().where(fields.c.id == rows["existing_emi"]["id"]).values(
        original_value=slip if agree else None, corrected_value=None, corrected_by=None))


@router.post("/applications/{application_id}/documents", status_code=201)
def upload_salary_slip(
    application_id: int,
    file: UploadFile,
    officer: Officer,
    confirmed: Annotated[bool, Form()] = False,
):
    """confirmed=True means the officer says it is a salary slip, whatever the app thinks."""
    suffix, content, rows = read_upload(file)
    kind = page_type(rows)
    if kind != SALARY_SLIP and not confirmed:
        guess = "" if kind == "other" else f" It looks like a {kind.replace('_', ' ')}."
        raise HTTPException(409, f"This does not look like a salary slip.{guess}")

    with db.transaction() as conn:
        get_open_application(conn, application_id)
        save_document(conn, application_id, SALARY_SLIP, suffix, content, extract_fields(rows))
        finish_upload(conn, application_id)
        action = "uploaded salary slip"
        if kind != SALARY_SLIP:
            action += f" (app read it as {kind}, officer confirmed)"
        db.log(conn, officer.id, action, application_id)
        return describe(conn, application_id)


@router.post("/applications/{application_id}/credit-report", status_code=201)
def upload_credit_report(
    application_id: int,
    file: UploadFile,
    officer: Officer,
    consent: Annotated[bool, Form()] = False,
    confirmed: Annotated[bool, Form()] = False,
):
    """consent: the applicant agreed. confirmed: the officer says it is this person's report."""
    if not consent:
        raise HTTPException(422, "The applicant must agree to the credit check (policy clause 2.2).")
    suffix, content, rows = read_upload(file)
    report = read_credit_report(rows)

    with db.transaction() as conn:
        application = get_open_application(conn, application_id)
        same_person = letters(report.name or "") == letters(application.applicant_name)
        if not confirmed:
            if not is_credit_report(rows):
                raise HTTPException(409, "This does not look like a credit report.")
            if not same_person:
                raise HTTPException(409, f"This report is for {report.name or 'an unreadable name'}, "
                                         f"not {application.applicant_name}.")
        document_id = save_document(conn, application_id, CREDIT_REPORT, suffix, content,
                                    report.fields | {"existing_emi": Found(None, None)})
        if report.loans:
            conn.execute(report_loans.insert(), [
                {"document_id": document_id, "lender": loan.lender, "kind": loan.kind,
                 "active": loan.active, "emi_paise": int(loan.emi * 100),
                 "overdue_paise": int(loan.overdue * 100)} for loan in report.loans])
        finish_upload(conn, application_id)
        action = "uploaded credit report with the applicant's consent"
        if not (is_credit_report(rows) and same_person):
            action += " (app doubted the report or the name, officer confirmed)"
        db.log(conn, officer.id, action, application_id)
        return describe(conn, application_id)


def clean_value(name: str, text: str) -> str:
    """Check a value typed by the officer."""
    if name == "credit_score":
        if text.lower() == NO_HISTORY:
            return NO_HISTORY
        if text.isascii() and text.isdigit() and LOWEST_SCORE <= int(text) <= HIGHEST_SCORE:
            return str(int(text))
        raise HTTPException(
            422, f"Enter a score from {LOWEST_SCORE} to {HIGHEST_SCORE}, or '{NO_HISTORY}'.")
    try:
        return str(TypeAdapter(Money).validate_python(text))
    except ValidationError:
        raise HTTPException(422, "Enter an amount in rupees, such as 12000 or 12000.50.")


@router.patch("/fields/{field_id}")
def correct_field(field_id: int, body: Correction, officer: Officer):
    with db.transaction() as conn:
        field = conn.execute(
            select(fields.c.name, documents.c.application_id)
            .join(documents, documents.c.id == fields.c.document_id)
            .where(fields.c.id == field_id)).one_or_none()
        if field is None:
            raise HTTPException(404, "Field not found.")
        application = get_open_application(conn, field.application_id)
        value = clean_value(field.name, body.value)
        rows = {row["name"]: row for row in get_fields(conn, application.id)}
        if field.name == "existing_emi":
            known = [rows[name]["value"] for name in ("loan_emi", "report_emi") if name in rows]
            if len(known) < 2 or None in known:
                raise HTTPException(409, "Check the EMI on the slip and in the report first.")
            if Decimal(value) < max(map(Decimal, known)):
                raise HTTPException(409, "The total cannot be less than either document shows.")
        conn.execute(fields.update().where(fields.c.id == field_id)
                     .values(corrected_value=value, corrected_by=officer.id))
        if application.status != "new":
            if field.name in ("loan_emi", "report_emi"):
                compare_emis(conn, application.id)
            set_status(conn, application.id, "extracted")  # the review must be run again
        db.log(conn, officer.id, f"corrected {field.name}", application.id)
        return describe(conn, application.id)


def get_case(conn, application) -> Case:
    present = get_document_types(conn, application.id)
    rows = get_fields(conn, application.id)
    return Case(
        applicant_name=application.applicant_name,
        amount=hundredths(application.amount_paise),
        annual_rate=hundredths(application.rate_points),
        months=application.months,
        missing=tuple(text for kind, text in REQUIRED.items() if kind not in present),
        unchecked=tuple(row["name"] for row in rows if row["needs_check"]),
        values={row["name"]: row["value"] for row in rows},
    )


@router.post("/applications/{application_id}/review")
def review(application_id: int, officer: Officer):
    with db.transaction() as conn:
        case = get_case(conn, get_open_application(conn, application_id))
    # The AI can take a minute. Do not keep the application locked while it writes.
    outcome = run_review(case)
    if outcome.get("problem"):
        raise HTTPException(409, outcome["problem"])

    with db.transaction() as conn:
        if get_case(conn, get_open_application(conn, application_id)) != case:
            raise HTTPException(409, "A value changed during the review. Run it again.")
        conn.execute(rule_results.delete().where(rule_results.c.application_id == application_id))
        conn.execute(rule_results.insert(), [
            {"application_id": application_id, "rule": result.rule, "passed": result.passed,
             "input_value": result.input_value, "clause": result.clause}
            for result in outcome["results"]])
        older = conn.scalar(select(func.count()).select_from(memos)
                            .where(memos.c.application_id == application_id))
        conn.execute(memos.insert().values(
            application_id=application_id, text=outcome["memo"], version=older + 1))
        set_status(conn, application_id, "reviewed")
        action = "ran review"
        if problem := outcome.get("notes_problem"):
            action += f" (no AI notes: {problem})"
        db.log(conn, officer.id, action, application_id)
        return describe(conn, application_id)


@router.post("/applications/{application_id}/decision")
def decide(application_id: int, body: Decision, officer: Officer):
    with db.transaction() as conn:
        application = get_open_application(conn, application_id)
        if application.status != "reviewed":
            raise HTTPException(409, "Run the review before deciding.")
        conn.execute(decisions.insert().values(
            application_id=application_id, officer_id=officer.id,
            decision=body.decision, reason=body.reason))
        set_status(conn, application_id, body.decision)
        db.log(conn, officer.id, body.decision, application_id)
        return describe(conn, application_id)
