"""The loan officer's screen. It only talks to the API, never to the database."""
import os

import requests
import streamlit as st

API = os.environ.get("LOANSENSE_API", "http://127.0.0.1:8000")
FIELD_NAMES = {"gross_salary": "Gross monthly salary (Rs.)", "loan_emi": "Existing loan EMI (Rs.)"}


def call(method, path, **kwargs):
    """Call the API, keep the updated application, and redraw the screen.

    If something goes wrong, show it and return the error code.
    """
    try:
        response = requests.request(method, API + path, timeout=30, **kwargs)
    except requests.RequestException:
        st.error("Cannot reach the API. Is it running?")
        return None
    if not response.ok:
        try:
            detail = response.json()["detail"]
        except (ValueError, KeyError):
            detail = "Something went wrong in the API."
        if isinstance(detail, list):  # validation errors come as a list
            detail = "; ".join(f"{e['loc'][-1]}: {e['msg']}" for e in detail)
        st.error(detail)
        return response.status_code
    st.session_state.application = response.json()
    st.rerun()


st.title("LoanSense AI")
st.warning("Fake data only. Never upload real member records, Aadhaar or PAN.")
officer = st.sidebar.text_input("Your name (loan officer)")
if st.sidebar.button("New application"):
    st.session_state.pop("application", None)
open_id = st.sidebar.number_input("Application number", min_value=1, step=1)
if st.sidebar.button("Open"):
    call("GET", f"/applications/{open_id}")
if not officer.strip():
    st.info("Enter your name on the left to start.")
    st.stop()

application = st.session_state.get("application")
if application is None:
    with st.form("new"):
        name = st.text_input("Applicant name")
        amount = st.number_input("Loan amount (Rs.)", min_value=1, value=100000, step=1000)
        rate = st.number_input("Interest rate (% a year)", 0.0, 50.0, value=12.0, step=0.25)
        months = st.number_input("Months to repay", 1, 360, value=24)
        if st.form_submit_button("Create application"):
            call("POST", "/applications",
                 json={"applicant_name": name, "amount": amount, "annual_rate": rate,
                       "months": months, "officer": officer})
    st.stop()

path = f"/applications/{application['id']}"
decided = application["status"] in ("approved", "rejected")
st.subheader(f"Application {application['id']}: {application['applicant_name']}")
st.caption(f"Status: {application['status']}")

if application["status"] == "new":
    slip = st.file_uploader("Salary slip", type=["pdf", "png", "jpg", "jpeg", "txt"])
    if slip:
        def upload(confirmed):
            with st.spinner("Reading the slip..."):
                return call("POST", path + "/documents",
                            data={"officer": officer, "confirmed": confirmed},
                            files={"file": (slip.name, slip.getvalue())})

        if st.button("Upload and read") and upload(confirmed=False) == 409:
            st.session_state.not_a_slip = slip.file_id
        if st.session_state.get("not_a_slip") == slip.file_id:
            if st.button("I checked: it is a salary slip"):
                upload(confirmed=True)
    st.stop()

st.markdown("#### Check the values")
for field in application["fields"]:
    label = FIELD_NAMES[field["name"]]
    if field["value"] is None:
        st.warning(f"{label} was not found. Please type it in and save.")
    elif field["needs_check"]:
        st.warning(f"{label} was hard to read. Compare it with the slip, then save it.")
    with st.form(f"field-{field['id']}"):
        value = st.text_input(label, field["value"] or "", disabled=decided)
        if field["corrected_by"]:
            st.caption(f"Read as {field['original_value'] or 'nothing'}, "
                       f"saved by {field['corrected_by']}")
        if st.form_submit_button("Save value", disabled=decided):
            call("PATCH", f"/fields/{field['id']}",
                 json={"value": value.replace(",", ""), "officer": officer})

if application["status"] == "extracted":
    if st.button("Run review", type="primary"):
        call("POST", path + "/review", json={"officer": officer})
    st.stop()

st.markdown("#### Rule check")
for result in application["rule_results"]:
    status = "Within limit" if result["passed"] else "Over limit"
    message = (f"{status}: {result['input_value']}. Rule: {result['rule']} "
               f"(policy clause {result['clause']})")
    (st.success if result["passed"] else st.error)(message)
st.markdown("#### Draft memo")
st.text(application["memo"]["text"])

st.markdown("#### Decision")
if decided:
    decision = application["decision"]
    st.info(f"{decision['decision'].title()} by {decision['officer']}")
    st.text(f"Reason: {decision['reason']}")
else:
    with st.form("decision"):
        choice = st.radio("Your decision", ["approved", "rejected"], index=None)
        reason = st.text_area("Reason")
        if st.form_submit_button("Record decision"):
            if choice is None:
                st.error("Choose approved or rejected.")
            else:
                call("POST", path + "/decision",
                     json={"decision": choice, "reason": reason, "officer": officer})
