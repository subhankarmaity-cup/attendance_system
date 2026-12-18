"""Core logic tests. Run with:  pytest -q"""
import os
import sys
import tempfile
from datetime import timedelta
from pathlib import Path

# Use a throw-away database and make sure no real email/SMS is attempted
_tmp = tempfile.mkdtemp()
os.environ["DB_PATH"] = str(Path(_tmp) / "test.db")
os.environ["SMTP_USER"] = ""
os.environ["SMTP_PASSWORD"] = ""
os.environ["TWILIO_ACCOUNT_SID"] = ""
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import attendance  # noqa: E402
import auth  # noqa: E402
import database  # noqa: E402
import reports  # noqa: E402

database.init_db()
auth.seed_admin()


def _make_user(email="ravi@example.com"):
    ok, msg = auth.register_employee("Ravi Kumar", email, "secret1", "IT", "9876543210")
    assert ok, msg
    user, _ = auth.authenticate(email, "secret1")
    return user


def test_register_validation_and_duplicate():
    ok, _ = auth.register_employee("A", "bad-email", "123", "IT", "12")
    assert not ok
    _make_user("dup@example.com")
    ok, msg = auth.register_employee("Dup", "dup@example.com", "secret1", "IT", "9876543210")
    assert not ok and "already" in msg


def test_login_wrong_password_and_admin():
    _make_user("login@example.com")
    assert auth.authenticate("login@example.com", "wrong")[0] is None
    admin, _ = auth.authenticate("admin@example.com", "Admin@123")
    assert admin and admin["role"] == "admin"


def test_passwords_are_hashed():
    user = _make_user("hash@example.com")
    assert user["password_hash"] != "secret1"


def test_check_in_out_flow_and_early_warning():
    user = _make_user("flow@example.com")
    attendance.set_value("min_work_hours", 8)
    ok, _ = attendance.check_in(user)
    assert ok
    assert not attendance.check_in(user)[0]  # second check-in blocked
    ok, msg, early = attendance.check_out(user)
    assert ok and early  # just checked in, so < 8 hours
    assert not attendance.check_out(user)[0]  # second check-out blocked
    rec = attendance.get_today(user["id"])
    assert rec["status"] == "Early Checkout"
    subjects = [n["subject"] for n in attendance.notification_log()]
    assert any("WARNING" in (s or "") for s in subjects)


def test_admin_can_lower_limit_and_no_warning():
    user = _make_user("limit@example.com")
    attendance.set_value("min_work_hours", 0.5)
    attendance.check_in(user)
    # pretend the employee checked in 1 hour ago
    with database.get_conn() as conn:
        past = (database.now() - timedelta(hours=1)).strftime(attendance.TIME_FMT)
        conn.execute("UPDATE attendance SET check_in = ? WHERE employee_id = ?", (past, user["id"]))
    ok, _, early = attendance.check_out(user)
    assert ok and not early
    assert attendance.get_today(user["id"])["status"] == "Completed"
    attendance.set_value("min_work_hours", 8)


def test_check_out_without_check_in():
    user = _make_user("noin@example.com")
    ok, _, _ = attendance.check_out(user)
    assert not ok


def test_report_files():
    df = reports.to_dataframe(attendance.attendance_records())
    assert not df.empty
    assert reports.to_excel_bytes(df)[:2] == b"PK"  # xlsx is a zip file
    assert b"Employee" in reports.to_csv_bytes(df)


def test_deactivated_user_cannot_login():
    user = _make_user("off@example.com")
    attendance.set_employee_active(user["id"], False)
    assert auth.authenticate("off@example.com", "secret1")[0] is None
