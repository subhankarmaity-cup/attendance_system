"""Central configuration.

Values are read from environment variables (or a local .env file).
On Streamlit Community Cloud they can also come from st.secrets.
"""
import os
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def get_setting(key, default=""):
    """Read a setting from env vars first, then from Streamlit secrets."""
    value = os.getenv(key)
    if value not in (None, ""):
        return value
    try:
        import streamlit as st

        if key in st.secrets:
            return str(st.secrets[key])
    except Exception:
        pass
    return default


DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)
REPORT_DIR = DATA_DIR / "reports"
REPORT_DIR.mkdir(exist_ok=True)

DB_PATH = Path(get_setting("DB_PATH", str(DATA_DIR / "attendance.db")))
TIMEZONE = ZoneInfo(get_setting("TIMEZONE", "Asia/Kolkata"))

# Default admin (created automatically the first time the app runs)
ADMIN_EMAIL = get_setting("ADMIN_EMAIL", "admin@example.com")
ADMIN_PASSWORD = get_setting("ADMIN_PASSWORD", "Admin@123")
ADMIN_NAME = get_setting("ADMIN_NAME", "System Admin")

# Email (SMTP). For Gmail use an "App Password", not your normal password.
SMTP_HOST = get_setting("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(get_setting("SMTP_PORT", "587"))
SMTP_USER = get_setting("SMTP_USER", "")
SMTP_PASSWORD = get_setting("SMTP_PASSWORD", "")
EMAIL_FROM = get_setting("EMAIL_FROM", SMTP_USER)

# SMS (Twilio). Leave blank to disable SMS.
TWILIO_ACCOUNT_SID = get_setting("TWILIO_ACCOUNT_SID", "")
TWILIO_AUTH_TOKEN = get_setting("TWILIO_AUTH_TOKEN", "")
TWILIO_FROM_NUMBER = get_setting("TWILIO_FROM_NUMBER", "")
DEFAULT_COUNTRY_CODE = get_setting("DEFAULT_COUNTRY_CODE", "+91")

DEPARTMENTS = [
    "Human Resources",
    "Finance",
    "IT",
    "Sales",
    "Marketing",
    "Operations",
    "Support",
    "Other",
]

# Defaults for admin-editable settings (stored in the database after first run)
DEFAULT_SETTINGS = {
    "min_work_hours": "8",       # minimum hours an employee must stay
    "office_start_time": "09:30",  # HH:MM
    "late_grace_minutes": "15",
}
