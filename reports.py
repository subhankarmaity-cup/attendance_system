"""Build report tables and Excel / CSV files."""
from io import BytesIO

import pandas as pd

import config
from database import now

COLUMNS = {
    "work_date": "Date",
    "name": "Employee",
    "department": "Department",
    "email": "Email",
    "mobile": "Mobile",
    "check_in": "Check In",
    "check_out": "Check Out",
    "hours_worked": "Hours Worked",
    "late": "Late",
    "status": "Status",
}


def to_dataframe(records):
    """Turn rows from attendance.attendance_records() into a clean table."""
    df = pd.DataFrame(records, columns=["employee_id", *COLUMNS.keys()])
    df = df.drop(columns=["employee_id"]).rename(columns=COLUMNS)
    if df.empty:
        return df
    df["Late"] = df["Late"].map({1: "Yes", 0: "No"})
    for col in ("Check In", "Check Out"):
        # keep only the clock time; the date is already in its own column
        df[col] = df[col].fillna("").astype(str).str[11:16]
    return df


def to_excel_bytes(df, sheet_name="Attendance"):
    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name=sheet_name)
        sheet = writer.sheets[sheet_name]
        for idx, col in enumerate(df.columns, start=1):
            longest = max([len(str(col))] + [len(str(v)) for v in df[col]]) if len(df) else len(str(col))
            sheet.column_dimensions[sheet.cell(row=1, column=idx).column_letter].width = min(longest + 3, 40)
        sheet.freeze_panes = "A2"
    return buffer.getvalue()


def to_csv_bytes(df):
    return df.to_csv(index=False).encode("utf-8-sig")  # utf-8-sig opens cleanly in Excel


def save_snapshot(df):
    """Store an Excel copy on the server under data/reports/. Returns the path."""
    stamp = now().strftime("%Y%m%d_%H%M%S")
    path = config.REPORT_DIR / f"attendance_report_{stamp}.xlsx"
    path.write_bytes(to_excel_bytes(df))
    return path
