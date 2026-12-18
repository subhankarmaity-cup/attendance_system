"""Attendance Management System - Streamlit app.

Run with:  streamlit run app.py
"""
from datetime import datetime, time, timedelta

import pandas as pd
import streamlit as st

import attendance
import auth
import config
import reports
from database import init_db, now

st.set_page_config(page_title="Attendance System", page_icon="🕒", layout="wide")


@st.cache_resource
def bootstrap():
    init_db()
    auth.seed_admin()
    return True


bootstrap()


# ------------------------------------------------------------------ helpers
def flash(kind, message):
    st.session_state["flash"] = (kind, message)


def show_flash():
    item = st.session_state.pop("flash", None)
    if item:
        kind, message = item
        getattr(st, kind)(message)


def logout():
    st.session_state.pop("user", None)
    st.rerun()


# ------------------------------------------------------------ logged-out UI
def login_register_page():
    st.title("🕒 Attendance Management System")
    show_flash()
    tab_login, tab_register = st.tabs(["Login", "New employee? Register"])

    with tab_login:
        with st.form("login_form"):
            email = st.text_input("Email")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Login", type="primary")
        if submitted:
            user, error = auth.authenticate(email, password)
            if user:
                st.session_state["user"] = user
                st.rerun()
            else:
                st.error(error)

    with tab_register:
        with st.form("register_form", clear_on_submit=True):
            name = st.text_input("Full name")
            email = st.text_input("Email", key="reg_email")
            c1, c2 = st.columns(2)
            password = c1.text_input("Create password", type="password", key="reg_pw")
            confirm = c2.text_input("Confirm password", type="password")
            department = st.selectbox("Department", config.DEPARTMENTS)
            mobile = st.text_input("Mobile number")
            submitted = st.form_submit_button("Register", type="primary")
        if submitted:
            if password != confirm:
                st.error("Passwords do not match.")
            else:
                ok, message = auth.register_employee(name, email, password, department, mobile)
                (st.success if ok else st.error)(message)


# ----------------------------------------------------------- employee page
def _clock(user):
    current = now()
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Date", current.strftime("%d %b %Y"))
    c2.metric("Time", current.strftime("%I:%M:%S %p"))
    c3.metric("Employee", user["name"])
    c4.metric("Department", user["department"])


if hasattr(st, "fragment"):
    _clock = st.fragment(run_every=1)(_clock)  # live ticking clock


def employee_page(user):
    st.title(f"Welcome, {user['name']}")
    show_flash()
    _clock(user)
    st.divider()

    record = attendance.get_today(user["id"])
    checked_in = record is not None
    checked_out = bool(record and record["check_out"])

    left, right = st.columns(2)
    if left.button("✅ Check In", disabled=checked_in, type="primary"):
        ok, message = attendance.check_in(user)
        flash("success" if ok else "error", message)
        st.rerun()
    if right.button(
        "🚪 Check Out",
        disabled=(not checked_in) or checked_out,
    ):
        ok, message, early = attendance.check_out(user)
        flash("warning" if early else ("success" if ok else "error"), message)
        st.rerun()

    st.subheader("Today")
    if not record:
        st.info("You have not checked in yet.")
    else:
        t1, t2, t3, t4 = st.columns(4)
        t1.metric("Check In", record["check_in"][11:16])
        t2.metric("Check Out", record["check_out"][11:16] if record["check_out"] else "--")
        t3.metric("Hours", f"{record['hours_worked']:.2f}" if record["hours_worked"] else "--")
        t4.metric("Status", record["status"] + (" (Late)" if record["late"] else ""))
    st.caption(f"Minimum working time required: {attendance.min_work_hours():g} hours")

    st.subheader("My attendance history")
    rows = attendance.employee_history(user["id"])
    if rows:
        df = reports.to_dataframe(
            [
                {**r, "name": user["name"], "department": user["department"],
                 "email": user["email"], "mobile": user["mobile"], "employee_id": user["id"]}
                for r in rows
            ]
        ).drop(columns=["Email", "Mobile"])
        st.dataframe(df, hide_index=True)
        st.download_button(
            "⬇ Download my attendance (Excel)",
            reports.to_excel_bytes(df),
            file_name="my_attendance.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    else:
        st.write("No records yet.")


# -------------------------------------------------------------- admin page
def admin_page(user):
    st.title("🛠 Admin Panel")
    show_flash()
    tab_emp, tab_att, tab_set, tab_log = st.tabs(
        ["Employees", "Attendance & Download", "Settings", "Notification log"]
    )

    with tab_emp:
        employees = attendance.list_employees()
        today_rows = attendance.attendance_records(start_date=now().date(), end_date=now().date())
        staff = [e for e in employees if e["role"] != "admin"]
        m1, m2, m3 = st.columns(3)
        m1.metric("Registered employees", len(staff))
        m2.metric("Checked in today", len(today_rows))
        m3.metric("Active accounts", sum(e["active"] for e in staff))
        df = pd.DataFrame(staff)
        if df.empty:
            st.info("No employees have registered yet.")
        else:
            df["active"] = df["active"].map({1: "Yes", 0: "No"})
            df = df.rename(columns={"name": "Name", "email": "Email", "mobile": "Mobile",
                                    "department": "Department", "active": "Active",
                                    "created_at": "Registered on"}).drop(columns=["role"])
            st.dataframe(df, hide_index=True)
            st.markdown("**Activate / deactivate an account**")
            choice = st.selectbox(
                "Employee", staff, format_func=lambda e: f"{e['name']} ({e['email']})"
            )
            c1, c2 = st.columns(2)
            if c1.button("Deactivate", disabled=not choice["active"]):
                attendance.set_employee_active(choice["id"], False)
                flash("success", f"{choice['name']} deactivated.")
                st.rerun()
            if c2.button("Activate", disabled=bool(choice["active"])):
                attendance.set_employee_active(choice["id"], True)
                flash("success", f"{choice['name']} activated.")
                st.rerun()

    with tab_att:
        today = now().date()
        f1, f2, f3 = st.columns(3)
        date_range = f1.date_input("Date range", (today - timedelta(days=30), today))
        department = f2.selectbox("Department", ["All"] + config.DEPARTMENTS)
        staff = [e for e in attendance.list_employees() if e["role"] != "admin"]
        person = f3.selectbox(
            "Employee", [None] + staff, format_func=lambda e: "All" if e is None else e["name"]
        )
        if isinstance(date_range, tuple) and len(date_range) == 2:
            start, end = date_range
        else:
            start = end = today
        records = attendance.attendance_records(
            start, end, department, person["id"] if person else None
        )
        df = reports.to_dataframe(records)
        st.write(f"{len(df)} record(s)")
        st.dataframe(df, hide_index=True)
        d1, d2, d3 = st.columns(3)
        d1.download_button(
            "⬇ Download Excel (.xlsx)",
            reports.to_excel_bytes(df),
            file_name=f"attendance_{start}_to_{end}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            disabled=df.empty,
        )
        d2.download_button(
            "⬇ Download CSV",
            reports.to_csv_bytes(df),
            file_name=f"attendance_{start}_to_{end}.csv",
            mime="text/csv",
            disabled=df.empty,
        )
        if d3.button("💾 Save snapshot on server", disabled=df.empty):
            path = reports.save_snapshot(df)
            st.success(f"Saved to {path.relative_to(config.BASE_DIR)}")

    with tab_set:
        st.markdown("**Working-time rules**")
        with st.form("settings_form"):
            hours = st.number_input(
                "Minimum hours an employee must stay",
                min_value=0.5, max_value=16.0, step=0.5, value=attendance.min_work_hours(),
            )
            hh, mm = (int(x) for x in attendance.office_start_time().split(":"))
            start_time = st.time_input("Office start time", value=time(hh, mm))
            grace = st.number_input(
                "Late grace period (minutes)", min_value=0, max_value=120, step=5,
                value=attendance.late_grace_minutes(),
            )
            if st.form_submit_button("Save settings", type="primary"):
                attendance.set_value("min_work_hours", hours)
                attendance.set_value("office_start_time", start_time.strftime("%H:%M"))
                attendance.set_value("late_grace_minutes", grace)
                st.success("Settings saved. Early check-out warnings now use the new limit.")

    with tab_log:
        log = attendance.notification_log()
        if not (config.SMTP_USER and config.SMTP_PASSWORD):
            st.info("Email is not configured, so emails are only logged here (status: skipped).")
        if not config.TWILIO_ACCOUNT_SID:
            st.info("SMS is not configured, so SMS messages are only logged here.")
        st.dataframe(pd.DataFrame(log), hide_index=True)


# -------------------------------------------------------------------- main
user = st.session_state.get("user")
if not user:
    login_register_page()
else:
    with st.sidebar:
        st.markdown(f"**{user['name']}**")
        st.caption(f"{user['role'].title()} · {user['department']}")
        if st.button("Logout"):
            logout()
    if user["role"] == "admin":
        admin_page(user)
    else:
        employee_page(user)
