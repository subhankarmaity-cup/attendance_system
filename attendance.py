"""Check-in / check-out logic, admin settings and queries."""
from datetime import datetime, timedelta

from database import get_conn, now
from notifier import notify

TIME_FMT = "%Y-%m-%d %H:%M:%S"


# ---------- admin-editable settings ----------
def get_value(key):
    with get_conn() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else None


def set_value(key, value):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, str(value)),
        )


def min_work_hours():
    return float(get_value("min_work_hours") or 8)


def office_start_time():
    return get_value("office_start_time") or "09:30"


def late_grace_minutes():
    return int(float(get_value("late_grace_minutes") or 15))


# ---------- helpers ----------
def _fmt_hours(hours):
    total_minutes = int(round(hours * 60))
    return f"{total_minutes // 60}h {total_minutes % 60:02d}m"


def get_today(employee_id):
    today = now().date().isoformat()
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM attendance WHERE employee_id = ? AND work_date = ?",
            (employee_id, today),
        ).fetchone()
    return dict(row) if row else None


# ---------- check in / out ----------
def check_in(employee):
    """Returns (ok, message)."""
    current = now()
    today = current.date().isoformat()
    if get_today(employee["id"]):
        return False, "You have already checked in today."

    hh, mm = (int(x) for x in office_start_time().split(":"))
    deadline = datetime.combine(current.date(), datetime.min.time()).replace(
        hour=hh, minute=mm
    ) + timedelta(minutes=late_grace_minutes())
    late = 1 if current > deadline else 0

    with get_conn() as conn:
        conn.execute(
            """INSERT INTO attendance (employee_id, work_date, check_in, late, status)
               VALUES (?, ?, ?, ?, 'Checked In')""",
            (employee["id"], today, current.strftime(TIME_FMT), late),
        )

    stamp = current.strftime("%d %b %Y, %I:%M %p")
    body = (
        f"Hello {employee['name']},\n\n"
        f"You checked IN on {stamp} ({employee['department']})."
        + (" You were marked LATE." if late else "")
        + f"\nMinimum working time today: {min_work_hours():g} hours."
    )
    notify(employee, "Check-in confirmed", body)
    return True, f"Checked in at {current.strftime('%I:%M %p')}." + (" (Late)" if late else "")


def check_out(employee):
    """Returns (ok, message, early_checkout)."""
    record = get_today(employee["id"])
    if record is None:
        return False, "You have not checked in today.", False
    if record["check_out"]:
        return False, "You have already checked out today.", False

    current = now()
    started = datetime.strptime(record["check_in"], TIME_FMT)
    hours = (current - started).total_seconds() / 3600
    required = min_work_hours()
    early = hours < required
    status = "Early Checkout" if early else "Completed"

    with get_conn() as conn:
        conn.execute(
            "UPDATE attendance SET check_out = ?, hours_worked = ?, status = ? WHERE id = ?",
            (current.strftime(TIME_FMT), round(hours, 2), status, record["id"]),
        )

    stamp = current.strftime("%d %b %Y, %I:%M %p")
    notify(
        employee,
        "Check-out confirmed",
        f"Hello {employee['name']},\n\nYou checked OUT on {stamp}. "
        f"Time worked today: {_fmt_hours(hours)}.",
    )
    if early:
        notify(
            employee,
            "WARNING: Early check-out",
            f"Hello {employee['name']},\n\nYou checked out after only {_fmt_hours(hours)}. "
            f"The minimum required time is {required:g} hours. "
            "This has been recorded as an early check-out.",
        )
        return (
            True,
            f"Checked out after {_fmt_hours(hours)}. Warning: minimum required is {required:g} hours.",
            True,
        )
    return True, f"Checked out. Time worked: {_fmt_hours(hours)}.", False


# ---------- queries ----------
def employee_history(employee_id, limit=60):
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM attendance WHERE employee_id = ? ORDER BY work_date DESC LIMIT ?",
            (employee_id, limit),
        ).fetchall()
    return [dict(r) for r in rows]


def list_employees():
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT id, name, email, mobile, department, role, active, created_at "
            "FROM employees ORDER BY name"
        ).fetchall()
    return [dict(r) for r in rows]


def set_employee_active(employee_id, active):
    with get_conn() as conn:
        conn.execute(
            "UPDATE employees SET active = ? WHERE id = ? AND role != 'admin'",
            (1 if active else 0, employee_id),
        )


def attendance_records(start_date=None, end_date=None, department=None, employee_id=None):
    sql = """
        SELECT a.work_date, e.id AS employee_id, e.name, e.department, e.email,
               e.mobile, a.check_in, a.check_out, a.hours_worked, a.late, a.status
        FROM attendance a JOIN employees e ON e.id = a.employee_id
        WHERE 1 = 1
    """
    params = []
    if start_date:
        sql += " AND a.work_date >= ?"
        params.append(str(start_date))
    if end_date:
        sql += " AND a.work_date <= ?"
        params.append(str(end_date))
    if department and department != "All":
        sql += " AND e.department = ?"
        params.append(department)
    if employee_id:
        sql += " AND e.id = ?"
        params.append(employee_id)
    sql += " ORDER BY a.work_date DESC, e.name"
    with get_conn() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [dict(r) for r in rows]


def notification_log(limit=200):
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT n.created_at, e.name, n.channel, n.recipient, n.subject, n.status, n.detail "
            "FROM notifications n LEFT JOIN employees e ON e.id = n.employee_id "
            "ORDER BY n.id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]
