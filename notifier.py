"""Email (SMTP) and SMS (Twilio) notifications.

If email or SMS is not configured, the message is only logged
(status = 'skipped'), so the app still works in demo mode.
"""
import smtplib
from email.message import EmailMessage

import requests

import config
from database import get_conn, now


def _log(employee_id, channel, recipient, subject, message, status, detail=""):
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO notifications
               (employee_id, channel, recipient, subject, message, status, detail, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                employee_id,
                channel,
                recipient,
                subject,
                message,
                status,
                detail,
                now().isoformat(sep=" "),
            ),
        )


def send_email(employee_id, to_email, subject, body):
    if not (config.SMTP_USER and config.SMTP_PASSWORD):
        _log(employee_id, "email", to_email, subject, body, "skipped", "SMTP not configured")
        return False
    try:
        msg = EmailMessage()
        msg["From"] = config.EMAIL_FROM or config.SMTP_USER
        msg["To"] = to_email
        msg["Subject"] = subject
        msg.set_content(body)
        with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=15) as server:
            server.starttls()
            server.login(config.SMTP_USER, config.SMTP_PASSWORD)
            server.send_message(msg)
        _log(employee_id, "email", to_email, subject, body, "sent")
        return True
    except Exception as exc:  # network / auth errors must never crash the app
        _log(employee_id, "email", to_email, subject, body, "failed", str(exc))
        return False


def _international(mobile):
    if mobile.startswith("+"):
        return mobile
    digits = "".join(ch for ch in mobile if ch.isdigit())
    return config.DEFAULT_COUNTRY_CODE + digits[-10:]


def send_sms(employee_id, mobile, body):
    if not (
        config.TWILIO_ACCOUNT_SID
        and config.TWILIO_AUTH_TOKEN
        and config.TWILIO_FROM_NUMBER
    ):
        _log(employee_id, "sms", mobile, "", body, "skipped", "Twilio not configured")
        return False
    try:
        url = (
            "https://api.twilio.com/2010-04-01/Accounts/"
            f"{config.TWILIO_ACCOUNT_SID}/Messages.json"
        )
        resp = requests.post(
            url,
            data={
                "To": _international(mobile),
                "From": config.TWILIO_FROM_NUMBER,
                "Body": body,
            },
            auth=(config.TWILIO_ACCOUNT_SID, config.TWILIO_AUTH_TOKEN),
            timeout=15,
        )
        if resp.status_code >= 400:
            _log(employee_id, "sms", mobile, "", body, "failed", resp.text[:300])
            return False
        _log(employee_id, "sms", mobile, "", body, "sent")
        return True
    except Exception as exc:
        _log(employee_id, "sms", mobile, "", body, "failed", str(exc))
        return False


def notify(employee, subject, message):
    """Send both an email and an SMS to the employee."""
    email_ok = send_email(employee["id"], employee["email"], subject, message)
    sms_ok = send_sms(employee["id"], employee["mobile"], f"{subject}: {message}")
    return email_ok, sms_ok
