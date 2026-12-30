"""Loan applications: create, upload, correct, review, decide. Officers only."""
import uuid
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import func, select

from agent.memo import write_memo
from agent.rules import calculate_emi, check_emi
from api import db
from api.auth import Officer
from api.db import applications, decisions, documents, fields, memos, rule_results, users
from dl.extract import FILE_TYPES, UnreadableDocument, read_rows
from dl.fields import extract_fields
from dl.page_type import SALARY_SLIP, page_type

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # phone photos are often 3 to 8 MB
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
    value: Money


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
        "status": application.status,
        "fields": get_fields(conn, application_id),
        "rule_results": [],
        "memo": None,
        "decision": None,
    }
    # After a correction the old results are out of date, so they are hidden until re-review.
    if application.status in ("reviewed", "approved", "rejected"):
        rules = conn.execute(
            select(rule_results.c.rule, rule_results.c.input_value, rule_results.c.passed,
                   rule_results.c.clause).where(rule_results.c.application_id == application_id))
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


@router.get("/applications/{application_id}")
def read_application(application_id: int, _: Officer):
    with db.transaction() as conn:
        return describe(conn, application_id)


@router.post("/applications/{application_id}/documents", status_code=201)
def upload_salary_slip(
    application_id: int,
    file: UploadFile,
    officer: Officer,
    confirmed: Annotated[bool, Form()] = False,
):
    """confirmed=True means the officer says it is a salary slip, whatever the app thinks."""
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in FILE_TYPES:
        raise HTTPException(415, "Upload a PDF, PNG, JPG or text file.")
    content = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "The file is larger than 10 MB.")
    # Reading takes a second or more, so it happens before the transaction starts.
    try:
        rows = read_rows(suffix, content)
    except UnreadableDocument as error:
        raise HTTPException(422, str(error))
    kind = page_type(rows)
    if kind != SALARY_SLIP and not confirmed:
        guess = "" if kind == "other" else f" It looks like a {kind.replace('_', ' ')}."
        raise HTTPException(409, f"This does not look like a salary slip.{guess}")

    with db.transaction() as conn:
        application = get_open_application(conn, application_id)
        if application.status != "new":
            raise HTTPException(409, "This application already has a salary slip.")
        # Use our own file name: an uploaded name could point outside the folder.
        file_name = f"{uuid.uuid4()}{suffix}"
        (db.storage_dir() / "uploads" / file_name).write_bytes(content)
        document_id = conn.execute(documents.insert().values(
            application_id=application_id, type=SALARY_SLIP, file_name=file_name,
        )).inserted_primary_key[0]
        conn.execute(fields.insert(), [
            {"document_id": document_id, "name": name, "confidence": found.confidence,
             "original_value": None if found.value is None else str(found.value)}
            for name, found in extract_fields(rows).items()
        ])
        set_status(conn, application_id, "extracted")
        action = "uploaded salary slip"
        if kind != SALARY_SLIP:
            action += f" (app read it as {kind}, officer confirmed)"
        db.log(conn, officer.id, action, application_id)
        return describe(conn, application_id)


@router.patch("/fields/{field_id}")
def correct_field(field_id: int, body: Correction, officer: Officer):
    with db.transaction() as conn:
        field = conn.execute(
            select(fields.c.name, documents.c.application_id)
            .join(documents, documents.c.id == fields.c.document_id)
            .where(fields.c.id == field_id)).one_or_none()
        if field is None:
            raise HTTPException(404, "Field not found.")
        get_open_application(conn, field.application_id)
        conn.execute(fields.update().where(fields.c.id == field_id)
                     .values(corrected_value=str(body.value), corrected_by=officer.id))
        set_status(conn, field.application_id, "extracted")  # the review must be run again
        db.log(conn, officer.id, f"corrected {field.name}", field.application_id)
        return describe(conn, field.application_id)


@router.post("/applications/{application_id}/review")
def review(application_id: int, officer: Officer):
    with db.transaction() as conn:
        application = get_open_application(conn, application_id)
        if application.status == "new":
            raise HTTPException(409, "Missing document: salary slip (policy clause 2.1).")
        rows = get_fields(conn, application_id)
        unchecked = [row["name"] for row in rows if row["needs_check"]]
        if unchecked:
            raise HTTPException(409, f"Check and save these values first: {', '.join(unchecked)}.")
        values = {row["name"]: Decimal(row["value"]) for row in rows}
        salary, existing_emi = values["gross_salary"], values["loan_emi"]
        if salary == 0:
            raise HTTPException(409, "Gross salary must be more than zero. Please correct it.")

        amount, rate = hundredths(application.amount_paise), hundredths(application.rate_points)
        new_emi = calculate_emi(amount, rate, application.months)
        result = check_emi(salary, existing_emi, new_emi)
        memo = write_memo(application.applicant_name, amount, rate, application.months,
                          salary, existing_emi, new_emi, result)
        conn.execute(rule_results.delete().where(rule_results.c.application_id == application_id))
        conn.execute(rule_results.insert().values(
            application_id=application_id, rule=result.rule, input_value=result.input_value,
            passed=result.passed, clause=result.clause))
        older = conn.scalar(select(func.count()).select_from(memos)
                            .where(memos.c.application_id == application_id))
        conn.execute(memos.insert().values(
            application_id=application_id, text=memo, version=older + 1))
        set_status(conn, application_id, "reviewed")
        db.log(conn, officer.id, "ran review", application_id)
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
