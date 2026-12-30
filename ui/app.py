"""The screen for officers and admins. It only talks to the API, never to the database."""
import os

import requests
import streamlit as st

API = os.environ.get("LOANSENSE_API", "http://127.0.0.1:8000")
FIELD_NAMES = {"gross_salary": "Gross monthly salary (Rs.)", "loan_emi": "Existing loan EMI (Rs.)"}


def send(method, path, **kwargs):
    """Call the API. If something goes wrong, show it. Return the response, or None."""
    token = st.session_state.get("user", {}).get("token")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        response = requests.request(method, API + path, headers=headers, timeout=30, **kwargs)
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

if st.sidebar.radio("Page", ["Loan applications", "Risk model demo"]) == "Risk model demo":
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

if application["status"] == "new":
    slip = st.file_uploader("Salary slip", type=["pdf", "png", "jpg", "jpeg", "txt"])
    if slip:
        def upload(confirmed):
            with st.spinner("Reading the slip..."):
                return call("POST", path + "/documents",
                            data={"confirmed": confirmed},
                            files={"file": (slip.name, slip.getvalue())})

        if st.button("Upload and read"):
            response = upload(confirmed=False)
            if response is not None and response.status_code == 409:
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
                 json={"value": value.replace(",", "")})

if application["status"] == "extracted":
    if st.button("Run review", type="primary"):
        call("POST", path + "/review")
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
                     json={"decision": choice, "reason": reason})
