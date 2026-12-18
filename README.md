# Attendance Management System

A Python + Streamlit mini project for employee / student attendance.

## Features
- Employee registration (name, email, password, department, mobile) and login
- Check In / Check Out with a live date and time dashboard
- Email + SMS after every check-in and check-out
- Warning email + SMS on early check-out (admin sets the minimum hours)
- Late check-in flag (admin sets office start time and grace minutes)
- Admin panel: employee details, activate / deactivate, attendance filters
- Download attendance as Excel (.xlsx) or CSV; save snapshots on the server
- All data stored in SQLite (`data/attendance.db`), passwords stored as salted hashes

## Project structure
```
app.py          Streamlit pages (login, employee dashboard, admin panel)
config.py       Settings (reads .env or Streamlit secrets)
database.py     SQLite tables and connection
auth.py         Registration, password hashing, login
attendance.py   Check in / out, early-checkout rule, queries, admin settings
notifier.py     Email (SMTP) and SMS (Twilio)
reports.py      Excel / CSV report builder
tests/          Automated tests (pytest)
```

## Run locally
```bash
python -m venv venv
venv\Scripts\activate          # Windows   (Mac/Linux: source venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env         # Windows   (Mac/Linux: cp .env.example .env)
streamlit run app.py
```
Open http://localhost:8501

Default admin login: `admin@example.com` / `Admin@123` (change it in `.env`).

## Email and SMS
Fill `SMTP_USER` and `SMTP_PASSWORD` in `.env` (Gmail needs an App Password) for email,
and the `TWILIO_*` values for SMS. If left blank the app still works and messages are
shown in Admin > Notification log with status "skipped".

## Tests
```bash
pip install pytest
pytest -q
```
