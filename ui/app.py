"""The screen for officers and admins. It only talks to the API, never to the database."""
import os
from decimal import Decimal

import requests
import streamlit as st

import look
from look import rupees

API = os.environ.get("LOANSENSE_API", "http://127.0.0.1:8000")
# The label on the screen, and where the value comes from.
FIELDS = {
    "gross_salary": ("Gross monthly salary", "Salary slip"),
    "loan_emi": ("EMI on the salary slip", "Salary slip"),
    "credit_score": ("Credit score", "Credit report"),
    "report_emi": ("Active EMIs in the credit report", "Credit report"),
    "overdue": ("Overdue amount", "Credit report"),
    "existing_emi": ("Total of all existing EMIs", "Both documents"),
}
FILE_TYPES = ["pdf", "png", "jpg", "jpeg", "txt"]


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


def sign_in_page():
    with st.container(key="signin"):
        picture, right = st.columns([11, 9])
        with picture:
            look.welcome()
        with right, st.container(key="form"):
            look.heading("Sign in", "Use the account your admin made for you.")
            with st.form("login"):
                username = st.text_input("Username")
                password = st.text_input("Password", type="password")
                if st.form_submit_button("Sign in", type="primary", width="stretch"):
                    response = send("POST", "/auth/login",
                                    json={"username": username, "password": password})
                    if response is not None and response.ok:
                        st.session_state.user = response.json()
                        st.rerun()
            st.caption("Fake data only. Never upload real member records, Aadhaar or PAN.")


def users_page():
    me = st.session_state.user
    look.heading("Users", "Officers review loans. Admins manage accounts and cannot see loans.")
    response = send("GET", "/users")
    if response is None or not response.ok:
        return
    with st.container(gap=None):
        for user in response.json():
            with st.container(key=f"row-user-{user['id']}"):
                name, role, status, button = st.columns([4, 2, 2, 2], vertical_alignment="center")
                name.text(user["username"])
                role.text(user["role"].title())
                status.text("Active" if user["active"] else "Disabled")
                action = "Disable" if user["active"] else "Enable"
                if user["username"] == me["username"]:
                    button.text("You")
                elif button.button(action, key=f"user-{user['id']}", width="stretch"):
                    changed = send("PATCH", f"/users/{user['id']}", json={"active": not user["active"]})
                    if changed is not None and changed.ok:
                        st.rerun()
    st.subheader("Add a user", anchor=False)
    with st.form("new-user", clear_on_submit=True):
        left, right = st.columns(2)
        username = left.text_input("Username")
        password = right.text_input("Password (at least 10 characters)", type="password")
        role = st.radio("Role", ["officer", "admin"], format_func=str.title, horizontal=True)
        if st.form_submit_button("Add user", type="primary"):
            added = send("POST", "/users",
                         json={"username": username, "password": password, "role": role})
            if added is not None and added.ok:
                st.rerun()


def policy_page():
    look.heading("Ask the policy", "Get an answer with the clause it comes from. "
                 "Everything runs on this computer, and your question is not sent anywhere.")
    with st.form("policy"):
        question = st.text_input("Question", max_chars=300,
                                 placeholder="Can his wife sign as guarantor?")
        if not st.form_submit_button("Ask", type="primary"):
            return
    with st.spinner("Searching the policy. Writing an answer can take a minute."):
        response = send("POST", "/policy/ask", timeout=240, json={"question": question})
    if response is None or not response.ok:
        return
    result = response.json()
    # st.text, not st.write: an answer must not be able to add links or pictures.
    if result["status"] == "answered":
        st.subheader("Answer", anchor=False)
        st.text(result["text"])
        st.caption("Written by AI. Check it against the clauses below.")
    else:
        st.warning(result["text"])
    for clause in result["clauses"]:
        with st.container(border=True):
            st.markdown(f"**Clause {clause['number']}** · {clause['section']}")
            st.text(clause["text"])


def risk_demo_page():
    look.heading("Risk model demo", "A model that learned from credit card customers of a bank in Taiwan in "
                 "2005. They do not represent patpedhi members, and no loan decision uses it.")
    response = send("GET", "/risk-demo")
    if response is None or not response.ok:
        return
    people = {person["number"]: person for person in response.json()}
    person = people[st.selectbox("Person", people, format_func=lambda n: f"Person {n}")]
    look.figures([
        ("Risk of missing the next payment", f"{person['risk']:.0%}"),
        (f"Flagged at {person['threshold']:.0%} or more", "Flagged" if person["flagged"] else "Not flagged"),
        ("What really happened", "Missed the payment" if person["defaulted"] else "Paid"),
    ])
    if person["defaulted"] != person["flagged"]:
        st.warning("The model was wrong about this person.")
    st.subheader("What moved the estimate most", anchor=False)
    for reason in person["reasons"]:
        st.text(f"{'↑ Raises' if reason['raises_risk'] else '↓ Lowers'}   {reason['text']}")


def applications_page():
    if application := st.session_state.get("application"):
        application_page(application)
        return
    title, button = st.columns([4, 1], vertical_alignment="bottom")
    with title:
        look.heading("Loan applications")
    if button.button("New application", type="primary", width="stretch"):
        new_application()
    response = send("GET", "/applications")
    if response is None or not response.ok:
        return
    rows = response.json()
    if not rows:
        st.info("No applications yet. Create the first one to upload a salary slip and a credit report.")
        return
    search = st.text_input("Search by name or number", placeholder="Search by name or number",
                           label_visibility="collapsed").strip().lower()
    found = [row for row in rows if search in row["applicant_name"].lower() or search == str(row["id"])]
    with st.container(gap=None):
        for row in found[:25]:
            with st.container(key=f"row-application-{row['id']}"):
                number, name, amount, status, button = st.columns(
                    [1, 5, 3, 3, 2], vertical_alignment="center")
                number.text(row["id"])
                name.text(row["applicant_name"])
                amount.text(f"{rupees(row['amount'])}, {row['months']} months")
                status.html(look.tag(row["status"]))
                if button.button("Open", key=f"open-{row['id']}", width="stretch"):
                    call("GET", f"/applications/{row['id']}")
    if len(found) > 25:
        st.caption(f"Showing the newest 25 of {len(found)}. Search to find an older one.")
    if not found:
        st.text("No application matches this search.")


@st.dialog("New application")
def new_application():
    with st.form("new", border=False):
        name = st.text_input("Applicant name")
        amount = st.number_input("Loan amount (₹)", min_value=1, value=100000, step=1000)
        left, right = st.columns(2)
        rate = left.number_input("Interest (% a year)", 0.0, 50.0, value=12.0, step=0.25)
        months = right.number_input("Months to repay", 1, 360, value=24)
        if st.form_submit_button("Create application", type="primary", width="stretch"):
            call("POST", "/applications",
                 json={"applicant_name": name, "amount": amount, "annual_rate": rate, "months": months})


def application_page(application):
    if st.button("All applications", icon=":material/arrow_back:", type="tertiary"):
        del st.session_state.application
        st.rerun()
    title, status = st.columns([4, 1], vertical_alignment="center")
    with title:
        look.heading(application["applicant_name"], f"Application {application['id']}")
    with status, st.container(key="status"):
        st.html(look.tag(application["status"]))
    look.figures([
        ("Loan", rupees(application["amount"])),
        ("Interest a year", f"{float(application['annual_rate']):g}%"),
        ("Months", str(application["months"])),
        ("EMI for this loan", rupees(application["new_emi"])),
    ])
    look.steps(application["status"])
    if application["status"] == "new":
        documents_step(application)
        return
    if application["status"] != "extracted":
        review_step(application)
    values_step(application)


def documents_step(application):
    slip, report = st.columns(2, gap="large")
    with slip:
        st.markdown("**Salary slip**  \nNot more than two months old.")
        if "salary_slip" in application["documents"]:
            st.success("Salary slip uploaded.")
        else:
            upload_box(application, "Salary slip", "/documents", "slip")
    with report:
        st.markdown("**Credit report**  \nAsk the applicant before you check it.")
        if "credit_report" in application["documents"]:
            st.success("Credit report uploaded.")
        else:
            consent = st.checkbox("The applicant agreed to a credit check")
            upload_box(application, "Credit report", "/credit-report", "report", consent=consent)


def upload_box(application, title, url, key, **data):
    """Upload one document. If the app doubts it, the officer can confirm it."""
    path = f"/applications/{application['id']}"
    file = st.file_uploader(title, type=FILE_TYPES, key=f"{key}-{path}", label_visibility="collapsed")
    if file is None:
        return

    def upload(confirmed):
        with st.spinner("Reading the document..."):
            return call("POST", path + url, data=data | {"confirmed": confirmed},
                        files={"file": (file.name, file.getvalue())})

    if st.button("Upload and read", key=f"{key}-button", type="primary"):
        response = upload(confirmed=False)
        if response is not None and response.status_code == 409:
            st.session_state.doubted = file.file_id
    if st.session_state.get("doubted") == file.file_id:
        if st.button("I checked: use this document", key=f"{key}-confirm"):
            upload(confirmed=True)


def show_value(field) -> str:
    if field["name"] == "credit_score":
        return field["value"].capitalize()
    return rupees(field["value"])


def value_form(field):
    label = FIELDS[field["name"]][0]
    hint = "300 to 900, or: no history" if field["name"] == "credit_score" else "In rupees"
    with st.form(f"field-{field['id']}", border=False):
        value = st.text_input(label, field["value"] or "", placeholder=hint)
        if st.form_submit_button("Save value"):
            call("PATCH", f"/fields/{field['id']}", json={"value": value.replace(",", "")})


def values_step(application):
    fields = application["fields"]
    values = {field["name"]: field["value"] for field in fields}
    decided = application["status"] in ("approved", "rejected")
    waiting = [field for field in fields if field["needs_check"]]
    st.subheader("Values from the documents", anchor=False)
    for field in waiting:
        label = FIELDS[field["name"]][0]
        with st.container(key=f"attention-{field['id']}"):
            if field["name"] == "existing_emi":
                slip, report = (rupees(values[name]) if values[name] else "nothing"
                                for name in ("loan_emi", "report_emi"))
                st.markdown(f"**The salary slip shows an EMI of {slip}, but the credit report shows {report}.** "
                            "Find out why, then enter the total of all EMIs.")
            elif field["value"] is None:
                st.markdown(f"**{label} was not found.** Please type it in.")
            else:
                st.markdown(f"**{label} was hard to read.** Compare it with the document, then save it.")
            value_form(field)
    with st.container(gap=None):
        for field in fields:
            if field["needs_check"]:
                continue
            label, source = FIELDS[field["name"]]
            with st.container(key=f"row-field-{field['id']}"):
                *columns, change = st.columns([4, 3, 4, 2], vertical_alignment="center")
                if field["corrected_by"]:
                    source = f"Saved by {field['corrected_by']}"
                    if field["original_value"]:
                        source += f", read as {field['original_value']}"
                look.value_row(columns, label, show_value(field), source)
                if not decided:
                    with change.popover("Change", width="stretch"):
                        value_form(field)
    if application["report_loans"]:
        st.subheader("Loans in the credit report", anchor=False)
        look.report_loans(application["report_loans"])
    if application["status"] == "extracted":
        if waiting:
            st.caption("Save the highlighted values first. Then you can run the review.")
        if st.button("Run review", type="primary", disabled=bool(waiting)):
            with st.spinner("Running the review. The AI notes can take a minute."):
                call("POST", f"/applications/{application['id']}/review", timeout=360)


def review_step(application):
    values = {field["name"]: field["value"] for field in application["fields"]}
    results = application["rule_results"]
    flagged = sum(result["passed"] is not True for result in results)
    st.subheader(f"{flagged} of {len(results)} checks {'needs' if flagged == 1 else 'need'} your attention"
                 if flagged else f"All {len(results)} checks are OK", anchor=False)
    look.salary_bar(Decimal(values["gross_salary"]), Decimal(values["existing_emi"]),
                    Decimal(application["new_emi"]))
    look.rules(results)

    title, button = st.columns([4, 1], vertical_alignment="bottom")
    title.subheader("Draft memo", anchor=False)
    button.download_button("Download", application["memo"]["text"], width="stretch",
                           file_name=f"memo-{application['id']}.txt")
    with st.container(key="memo"):
        st.text(application["memo"]["text"])

    st.subheader("Decision", anchor=False)
    if decision := application["decision"]:
        with st.container(border=True):
            st.markdown(f"**{decision['decision'].title()} by {decision['officer']}**")
            st.text(decision["reason"])
        return
    with st.form("decision"):
        choice = st.radio("Your decision", ["approved", "rejected"], index=None, horizontal=True,
                          format_func={"approved": "Approve", "rejected": "Reject"}.get)
        reason = st.text_area("Reason", placeholder="Write what you based the decision on.")
        if st.form_submit_button("Record decision", type="primary"):
            if choice is None:
                st.error("Choose approve or reject.")
            else:
                call("POST", f"/applications/{application['id']}/decision",
                     json={"decision": choice, "reason": reason})


st.set_page_config(page_title="LoanSense", page_icon=":material/account_balance:", layout="wide")
look.load_style()
user = st.session_state.get("user")
if user is None:
    st.navigation([st.Page(sign_in_page, title="LoanSense")], position="hidden").run()
    st.stop()
if user["role"] == "admin":
    pages = [st.Page(users_page, title="Users", icon=":material/group:")]
else:
    pages = [st.Page(applications_page, title="Loan applications", icon=":material/folder_open:"),
             st.Page(policy_page, title="Ask the policy", icon=":material/menu_book:"),
             st.Page(risk_demo_page, title="Risk model demo", icon=":material/monitoring:")]
page = st.navigation(pages, position="hidden")
with st.sidebar:
    st.html('<p class="side-brand">LoanSense</p>')
    for item in pages:
        st.page_link(item)
    st.divider()
    look.signed_in(user)
    if st.button("Sign out", width="stretch"):
        send("POST", "/auth/logout")
        st.session_state.clear()
        st.rerun()
    st.html('<p class="side-note"><b>Fake data only.</b> Never upload real member records, Aadhaar or PAN.</p>')
page.run()
