"""The LoanSense API: create, upload, correct, review, decide.

There is no login yet (week 5), so the officer's name is simply sent with each request.
"""
import uuid
from contextlib import asynccontextmanager
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field, StringConstraints

from agent.memo import write_memo
from agent.rules import calculate_emi, check_emi
from api import db
from dl.extract import FILE_TYPES, UnreadableDocument, read_rows
from dl.fields import extract_fields
from dl.page_type import SALARY_SLIP, page_type

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # phone photos are often 3 to 8 MB
# Below this, the officer must check the value first. A starting guess: tune it on real mistakes.
MIN_CONFIDENCE = 0.90

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Money = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]


class NewApplication(BaseModel):
    applicant_name: Text
    amount: Annotated[Money, Field(gt=0)]
    annual_rate: Annotated[Decimal, Field(ge=0, le=50, decimal_places=2)]
    months: Annotated[int, Field(ge=1, le=360)]
    officer: Text


class Correction(BaseModel):
    value: Money
    officer: Text


class ReviewRequest(BaseModel):
    officer: Text


class Decision(BaseModel):
    decision: Literal["approved", "rejected"]
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=500)]
    officer: Text


@asynccontextmanager
async def lifespan(app):
    db.create_tables()
    yield


app = FastAPI(title="LoanSense AI", lifespan=lifespan)


def get_open_application(conn, application_id):
    """Fetch an application that can still be changed."""
    row = get_application(conn, application_id)
    if row["status"] in ("approved", "rejected"):
        raise HTTPException(409, "This application has already been decided.")
    return row


def get_application(conn, application_id):
    row = conn.execute("SELECT * FROM applications WHERE id = ?", (application_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Application not found.")
    return row


def get_fields(conn, application_id):
    rows = conn.execute(
        """SELECT f.*, COALESCE(f.corrected_value, f.original_value) AS value
           FROM fields f JOIN documents d ON d.id = f.document_id
           WHERE d.application_id = ? ORDER BY f.id""",
        (application_id,),
    ).fetchall()
    return [dict(row) | {"needs_check": needs_check(row)} for row in rows]


def needs_check(field) -> bool:
    """True until the officer saves a value that was missing or that OCR was unsure about."""
    if field["corrected_by"]:
        return False
    if field["value"] is None:
        return True
    return field["confidence"] is not None and field["confidence"] < MIN_CONFIDENCE


def set_status(conn, application_id, status):
    conn.execute("UPDATE applications SET status = ? WHERE id = ?", (status, application_id))


def log(conn, officer, action, application_id):
    conn.execute(
        "INSERT INTO audit_log (officer, action, application_id) VALUES (?, ?, ?)",
        (officer, action, application_id),
    )


def describe(conn, application_id):
    """Everything the officer's screen needs about one application."""
    application = dict(get_application(conn, application_id))
    # After a correction the old results are out of date, so they are hidden until re-review.
    is_current = application["status"] in ("reviewed", "approved", "rejected")
    rules = conn.execute(
        "SELECT rule, input_value, passed, clause FROM rule_results WHERE application_id = ?",
        (application_id,),
    ).fetchall()
    memo = conn.execute(
        "SELECT text, version FROM memos WHERE application_id = ? ORDER BY version DESC LIMIT 1",
        (application_id,),
    ).fetchone()
    decision = conn.execute(
        "SELECT officer, decision, reason, time FROM decisions WHERE application_id = ?",
        (application_id,),
    ).fetchone()
    return application | {
        "fields": get_fields(conn, application_id),
        "rule_results": [dict(r) | {"passed": bool(r["passed"])} for r in rules] if is_current else [],
        "memo": dict(memo) if memo and is_current else None,
        "decision": dict(decision) if decision else None,
    }


@app.post("/applications", status_code=201)
def create_application(body: NewApplication):
    with db.transaction() as conn:
        application_id = conn.execute(
            """INSERT INTO applications (applicant_name, amount, annual_rate, months, created_by)
               VALUES (?, ?, ?, ?, ?)""",
            (
                body.applicant_name,
                str(body.amount),
                str(body.annual_rate),
                body.months,
                body.officer,
            ),
        ).lastrowid
        log(conn, body.officer, "created application", application_id)
        return describe(conn, application_id)


@app.get("/applications/{application_id}")
def read_application(application_id: int):
    with db.transaction() as conn:
        return describe(conn, application_id)


@app.post("/applications/{application_id}/documents", status_code=201)
def upload_salary_slip(
    application_id: int,
    file: UploadFile,
    officer: Annotated[Text, Form()],
    confirmed: Annotated[bool, Form()] = False,
):
    """confirmed=True means the officer says it is a salary slip, whatever the app thinks."""
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in FILE_TYPES:
        raise HTTPException(415, "Upload a PDF, PNG, JPG or text file.")
    content = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "The file is larger than 10 MB.")
    try:
        rows = read_rows(suffix, content)
    except UnreadableDocument as error:
        raise HTTPException(422, str(error))
    kind = page_type(rows)
    if kind != SALARY_SLIP and not confirmed:
        guess = "" if kind == "other" else f" It looks like a {kind.replace('_', ' ')}."
        raise HTTPException(409, f"This does not look like a salary slip.{guess}")
    values = extract_fields(rows)

    with db.transaction() as conn:
        application = get_open_application(conn, application_id)
        if application["status"] != "new":
            raise HTTPException(409, "This application already has a salary slip.")
        # Use our own file name: an uploaded name could point outside the folder.
        path = db.storage_dir() / "uploads" / f"{uuid.uuid4()}{suffix}"
        path.write_bytes(content)
        document_id = conn.execute(
            "INSERT INTO documents (application_id, type, file_path) VALUES (?, 'salary_slip', ?)",
            (application_id, str(path)),
        ).lastrowid
        for name, found in values.items():
            conn.execute(
                """INSERT INTO fields (document_id, name, original_value, confidence)
                   VALUES (?, ?, ?, ?)""",
                (
                    document_id,
                    name,
                    None if found.value is None else str(found.value),
                    found.confidence,
                ),
            )
        set_status(conn, application_id, "extracted")
        action = "uploaded salary slip"
        if kind != SALARY_SLIP:
            action += f" (app read it as {kind}, officer confirmed)"
        log(conn, officer, action, application_id)
        return describe(conn, application_id)


@app.patch("/fields/{field_id}")
def correct_field(field_id: int, body: Correction):
    with db.transaction() as conn:
        row = conn.execute(
            """SELECT f.name, d.application_id FROM fields f
               JOIN documents d ON d.id = f.document_id WHERE f.id = ?""",
            (field_id,),
        ).fetchone()
        if row is None:
            raise HTTPException(404, "Field not found.")
        application_id = row["application_id"]
        get_open_application(conn, application_id)
        conn.execute(
            "UPDATE fields SET corrected_value = ?, corrected_by = ? WHERE id = ?",
            (str(body.value), body.officer, field_id),
        )
        set_status(conn, application_id, "extracted")  # the review must be run again
        log(conn, body.officer, f"corrected {row['name']}", application_id)
        return describe(conn, application_id)


@app.post("/applications/{application_id}/review")
def review(application_id: int, body: ReviewRequest):
    with db.transaction() as conn:
        application = get_open_application(conn, application_id)
        if application["status"] == "new":
            raise HTTPException(409, "Missing document: salary slip (policy clause 2.1).")
        if application["annual_rate"] is None:
            raise HTTPException(
                409, "This older application has no interest rate or months. Create a new one."
            )
        rows = get_fields(conn, application_id)
        unchecked = [row["name"] for row in rows if row["needs_check"]]
        if unchecked:
            raise HTTPException(409, f"Check and save these values first: {', '.join(unchecked)}.")
        fields = {row["name"]: row["value"] for row in rows}
        salary, existing_emi = Decimal(fields["gross_salary"]), Decimal(fields["loan_emi"])
        if salary == 0:
            raise HTTPException(409, "Gross salary must be more than zero. Please correct it.")

        amount, rate = Decimal(application["amount"]), Decimal(application["annual_rate"])
        months = application["months"]
        new_emi = calculate_emi(amount, rate, months)
        result = check_emi(salary, existing_emi, new_emi)
        memo = write_memo(
            application["applicant_name"],
            amount,
            rate,
            months,
            salary,
            existing_emi,
            new_emi,
            result,
        )
        conn.execute("DELETE FROM rule_results WHERE application_id = ?", (application_id,))
        conn.execute(
            """INSERT INTO rule_results (application_id, rule, input_value, passed, clause)
               VALUES (?, ?, ?, ?, ?)""",
            (application_id, result.rule, result.input_value, result.passed, result.clause),
        )
        conn.execute(
            """INSERT INTO memos (application_id, text, version)
               SELECT ?, ?, COUNT(*) + 1 FROM memos WHERE application_id = ?""",
            (application_id, memo, application_id),
        )
        set_status(conn, application_id, "reviewed")
        log(conn, body.officer, "ran review", application_id)
        return describe(conn, application_id)


@app.post("/applications/{application_id}/decision")
def decide(application_id: int, body: Decision):
    with db.transaction() as conn:
        application = get_open_application(conn, application_id)
        if application["status"] != "reviewed":
            raise HTTPException(409, "Run the review before deciding.")
        conn.execute(
            "INSERT INTO decisions (application_id, officer, decision, reason) VALUES (?, ?, ?, ?)",
            (application_id, body.officer, body.decision, body.reason),
        )
        set_status(conn, application_id, body.decision)
        log(conn, body.officer, body.decision, application_id)
        return describe(conn, application_id)
