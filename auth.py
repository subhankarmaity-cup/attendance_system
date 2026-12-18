"""Registration, password hashing and login."""
import hashlib
import hmac
import os
import re
import sqlite3

import config
from database import get_conn, now

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
ITERATIONS = 200_000


def hash_password(password, salt=None):
    salt = salt or os.urandom(16).hex()
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt), ITERATIONS
    )
    return digest.hex(), salt


def verify_password(password, password_hash, salt):
    candidate, _ = hash_password(password, salt)
    return hmac.compare_digest(candidate, password_hash)


def clean_mobile(mobile):
    """Return digits only (keeps a leading + if present)."""
    mobile = mobile.strip()
    plus = "+" if mobile.startswith("+") else ""
    return plus + re.sub(r"\D", "", mobile)


def validate_registration(name, email, password, department, mobile):
    """Return a list of error messages (empty list means valid)."""
    errors = []
    if len(name.strip()) < 2:
        errors.append("Name must be at least 2 characters.")
    if not EMAIL_RE.match(email.strip()):
        errors.append("Enter a valid email address.")
    if len(password) < 6:
        errors.append("Password must be at least 6 characters.")
    if not department:
        errors.append("Select a department.")
    digits = re.sub(r"\D", "", mobile)
    if not 10 <= len(digits) <= 13:
        errors.append("Enter a valid mobile number (10 to 13 digits).")
    return errors


def register_employee(name, email, password, department, mobile, role="employee"):
    """Create an account. Returns (ok, message)."""
    errors = validate_registration(name, email, password, department, mobile)
    if errors:
        return False, " ".join(errors)
    pw_hash, salt = hash_password(password)
    try:
        with get_conn() as conn:
            conn.execute(
                """INSERT INTO employees
                   (name, email, mobile, department, password_hash, salt, role, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    name.strip(),
                    email.strip().lower(),
                    clean_mobile(mobile),
                    department,
                    pw_hash,
                    salt,
                    role,
                    now().isoformat(sep=" "),
                ),
            )
    except sqlite3.IntegrityError:
        return False, "This email is already registered."
    return True, "Registration successful. You can log in now."


def authenticate(email, password):
    """Return the employee row if credentials are valid, else (None, reason)."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM employees WHERE email = ?", (email.strip().lower(),)
        ).fetchone()
    if row is None or not verify_password(password, row["password_hash"], row["salt"]):
        return None, "Invalid email or password."
    if not row["active"]:
        return None, "This account has been deactivated. Contact the admin."
    return dict(row), ""


def seed_admin():
    """Create the default admin account if no admin exists."""
    with get_conn() as conn:
        exists = conn.execute(
            "SELECT 1 FROM employees WHERE role = 'admin' LIMIT 1"
        ).fetchone()
    if not exists:
        register_employee(
            config.ADMIN_NAME,
            config.ADMIN_EMAIL,
            config.ADMIN_PASSWORD,
            "Other",
            "0000000000",
            role="admin",
        )
