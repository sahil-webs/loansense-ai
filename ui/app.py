"""The screen for officers and admins. It only talks to the API, never to the database."""
import os

import requests
import streamlit as st

API = os.environ.get("LOANSENSE_API", "http://127.0.0.1:8000")
FIELD_NAMES = {
    "gross_salary": "Gross monthly salary (Rs.)",
    "loan_emi": "EMI on the salary slip (Rs.)",
    "credit_score": "Credit score (300 to 900, or: no history)",
    "report_emi": "Active EMIs in the credit report (Rs.)",
    "overdue": "Overdue amount in the credit report (Rs.)",
    "existing_emi": "Total of all existing EMIs (Rs.)",
}


def send(method, path, timeout=30, **kwargs):
    """Call the API. If something goes wrong, show it. Return the response, or None."""
    token = st.session_state.get("user", {}).get("token")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        response = requests.request(method, API + path, headers=headers, timeout=timeout, **kwargs)
    except requests.RequestException:
        st.error("Cannot reach the API. Is it running?")
        return None
    if response.ok:
        return response
    if response.status_code == 401 and token:  # the session ended
        st.session_state.clear()
        st.rerun()
    try:
        detail = response.json()["detail"]
    except (ValueError, KeyError):
        detail = "Something went wrong in the API."
    if isinstance(detail, list):  # validation errors come as a list
        detail = "; ".join(f"{e['loc'][-1]}: {e['msg']}" for e in detail)
    st.error(detail)
    return response


def call(method, path, **kwargs):
    """Send a change, keep the updated application, and redraw the screen."""
    response = send(method, path, **kwargs)
    if response is not None and response.ok:
        st.session_state.application = response.json()
        st.rerun()
    return response


def login_page():
    with st.form("login"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        if st.form_submit_button("Sign in"):
            response = send("POST", "/auth/login", json={"username": username, "password": password})
            if response is not None and response.ok:
                st.session_state.user = response.json()
                st.rerun()


def users_page(me):
    st.subheader("Users")
    response = send("GET", "/users")
    if response is None or not response.ok:
        return
    for user in response.json():
        name, role, button = st.columns([3, 2, 2])
        name.text(user["username"])
        role.text(user["role"] if user["active"] else f"{user['role']} (disabled)")
        action = "Disable" if user["active"] else "Enable"
        if user["username"] != me["username"] and button.button(action, key=f"user-{user['id']}"):
            changed = send("PATCH", f"/users/{user['id']}", json={"active": not user["active"]})
            if changed is not None and changed.ok:
                st.rerun()
    with st.form("new-user", clear_on_submit=True):
        st.markdown("#### Add a user")
        username = st.text_input("Username")
        password = st.text_input("Password (at least 10 characters)", type="password")
        role = st.radio("Role", ["officer", "admin"])
        if st.form_submit_button("Add user"):
            added = send("POST", "/users",
                         json={"username": username, "password": password, "role": role})
            if added is not None and added.ok:
                st.rerun()


def policy_page():
    st.subheader("Ask the policy")
    st.caption("Everything runs on this computer. Your question is not sent anywhere.")
    with st.form("policy"):
        question = st.text_input("Question", max_chars=300,
                                 placeholder="Can his wife sign as guarantor?")
        if not st.form_submit_button("Ask"):
            return
    with st.spinner("Searching the policy. Writing an answer can take a minute."):
        response = send("POST", "/policy/ask", timeout=240, json={"question": question})
    if response is None or not response.ok:
        return
    result = response.json()
    # st.text, not st.write: an answer must not be able to add links or pictures.
    if result["status"] == "answered":
        st.markdown("#### Answer")
        st.text(result["text"])
        st.caption("Written by AI. Check it against the clauses below.")
    else:
        st.warning(result["text"])
    for clause in result["clauses"]:
        with st.container(border=True):
            st.markdown(f"**Clause {clause['number']}** · {clause['section']}")
            st.text(clause["text"])


def risk_demo_page():
    st.subheader("Risk model demo")
    st.info("This is not part of any loan decision. It shows credit card customers of a bank in "
            "Taiwan in 2005, from a public dataset. They do not represent patpedhi members.")
    response = send("GET", "/risk-demo")
    if response is None or not response.ok:
        return
    people = {person["number"]: person for person in response.json()}
    person = people[st.selectbox("Person", people, format_func=lambda n: f"Person {n}")]
    st.metric("Estimated risk of missing the next payment", f"{person['risk']:.0%}")
    st.text(f"The model {'flags' if person['flagged'] else 'does not flag'} this person. "
            f"It flags a risk of {person['threshold']:.0%} or more.")
    st.markdown("#### What moved the estimate most")
    for reason in person["reasons"]:
        st.text(f"{'▲ raises' if reason['raises_risk'] else '▼ lowers'}   {reason['text']}")
    st.markdown("#### What really happened")
    st.text("Missed the next payment." if person["defaulted"] else "Paid.")
    if person["defaulted"] != person["flagged"]:
        st.warning("The model was wrong about this person.")


st.title("LoanSense AI")
st.warning("Fake data only. Never upload real member records, Aadhaar or PAN.")
me = st.session_state.get("user")
if me is None:
    login_page()
    st.stop()
st.sidebar.text(f"Signed in as {me['username']} ({me['role']})")
if st.sidebar.button("Sign out"):
    send("POST", "/auth/logout")
    st.session_state.clear()
    st.rerun()
if me["role"] == "admin":
    users_page(me)
    st.stop()

page = st.sidebar.radio("Page", ["Loan applications", "Ask the policy", "Risk model demo"])
if page == "Ask the policy":
    policy_page()
    st.stop()
if page == "Risk model demo":
    risk_demo_page()
    st.stop()
if st.sidebar.button("New application"):
    st.session_state.pop("application", None)
open_id = st.sidebar.number_input("Application number", min_value=1, step=1)
if st.sidebar.button("Open"):
    call("GET", f"/applications/{open_id}")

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
                       "months": months})
    st.stop()

path = f"/applications/{application['id']}"
decided = application["status"] in ("approved", "rejected")
st.subheader(f"Application {application['id']}: {application['applicant_name']}")
st.caption(f"Status: {application['status']}")



def upload_box(title, url, key, **data):
    """Upload one document. If the app doubts it, the officer can confirm it."""
    file = st.file_uploader(title, type=["pdf", "png", "jpg", "jpeg", "txt"], key=f"{key}-{path}")
    if file is None:
        return

    def upload(confirmed):
        with st.spinner("Reading the document..."):
            return call("POST", path + url, data=data | {"confirmed": confirmed},
                        files={"file": (file.name, file.getvalue())})

    if st.button("Upload and read", key=f"{key}-button"):
        response = upload(confirmed=False)
        if response is not None and response.status_code == 409:
            st.session_state.doubted = file.file_id
    if st.session_state.get("doubted") == file.file_id:
        if st.button("I checked: use this document", key=f"{key}-confirm"):
            upload(confirmed=True)


if application["status"] == "new":
    if "salary_slip" in application["documents"]:
        st.success("Salary slip uploaded.")
    else:
        upload_box("Salary slip", "/documents", "slip")
    if "credit_report" in application["documents"]:
        st.success("Credit report uploaded.")
    else:
        consent = st.checkbox("The applicant agreed to a credit check")
        upload_box("Credit report", "/credit-report", "report", consent=consent)
    st.stop()

values = {field["name"]: field["value"] for field in application["fields"]}
if application["report_loans"]:
    st.markdown("#### Loans in the credit report")
    st.table([{"Lender": loan["lender"], "Type": loan["kind"],
               "Status": "Active" if loan["active"] else "Closed",
               "EMI (Rs.)": loan["emi"], "Overdue (Rs.)": loan["overdue"]}
              for loan in application["report_loans"]])

st.markdown("#### Check the values")
for field in application["fields"]:
    label = FIELD_NAMES[field["name"]]
    if field["name"] == "existing_emi" and field["needs_check"]:
        slip, report = (f"{float(values[name]):,.2f}" if values[name] else "?"
                        for name in ("loan_emi", "report_emi"))
        st.warning(f"The salary slip shows an EMI of Rs. {slip}, but the credit report shows "
                   f"Rs. {report}. Find out why, then enter the "
                   "total of all EMIs.")
    elif field["value"] is None:
        st.warning(f"{label} was not found. Please type it in and save.")
    elif field["needs_check"]:
        st.warning(f"{label} was hard to read. Compare it with the document, then save it.")
    with st.form(f"field-{field['id']}"):
        value = st.text_input(label, field["value"] or "", disabled=decided)
        if field["corrected_by"]:
            st.caption(f"Read as {field['original_value'] or 'nothing'}, "
                       f"saved by {field['corrected_by']}")
        if st.form_submit_button("Save value", disabled=decided):
            call("PATCH", f"/fields/{field['id']}",
                 json={"value": value.replace(",", "")})

if application["status"] == "extracted":
    if st.button("Run review", type="primary"):
        with st.spinner("Running the review. The AI notes can take a minute."):
            call("POST", path + "/review", timeout=360)
    st.stop()

st.markdown("#### Rule check")
for result in application["rule_results"]:
    show, status = {True: (st.success, "OK"), False: (st.error, "Needs closer review"),
                    None: (st.info, "Officer to judge")}[result["passed"]]
    show(f"{status}: {result['input_value']}. Rule: {result['rule']} "
         f"(policy clause {result['clause']})")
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
                     json={"decision": choice, "reason": reason})
