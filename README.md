# Student Analytics Platform

A Python-based analytics platform that helps educational institutions
track academic performance, monitor attendance/engagement, identify
at-risk students early, and generate actionable reports for teachers
and administrators.

## Features

- **Academic records storage** — SQLite database for students, departments, courses, exam records, and attendance
- **Attendance & participation tracking** — per-session status (Present/Absent/Late/Excused) + participation scores
- **Exam performance trend analysis** — per-student and per-course trends over time (pandas)
- **At-risk student identification** — rule-based (score + attendance thresholds) and an optional logistic-regression risk model
- **Performance dashboards** — matplotlib charts: department/class comparison, at-risk distribution, attendance histogram, performance-vs-attendance scatter, individual trend lines
- **Class/department comparison** — aggregate performance rollups
- **Personalized recommendations** — rule-based, explainable improvement suggestions per student
- **Teacher & administrator reports** — JSON + plain-text, ready to export/print/email

## Project Structure

```
student_analytics_platform/
├── models.py              # OOP domain classes (Student, Course, Department, ExamRecord, AttendanceRecord)
├── database.py             # SQLite persistence layer (DatabaseManager)
├── data_handler.py          # CSV/JSON import & export (DataHandler)
├── analytics.py            # pandas-based analytics engine (AnalyticsEngine)
├── recommender.py          # personalized recommendations (RecommendationEngine)
├── visualization.py        # matplotlib dashboards (DashboardGenerator)
├── report_generator.py     # teacher/admin reports (ReportGenerator)
├── exceptions.py           # custom exception hierarchy
├── logger_config.py        # centralized logging setup
├── generate_sample_data.py # creates demo CSV data
├── main.py                 # end-to-end demo runner
├── data/                   # input CSV files
├── charts/                 # generated PNG dashboards
├── outputs/                # generated JSON/text reports
├── logs/                   # application log file
└── requirements.txt
```

## Setup

```bash
pip install -r requirements.txt
```

## Usage

1. **Generate sample data** (or replace with your own CSV/JSON files in `data/` using the same columns):
   ```bash
   python generate_sample_data.py
   ```

2. **Run the full pipeline** (imports data, runs analytics, builds dashboards, generates reports):
   ```bash
   python main.py
   ```

3. Check results:
   - `charts/*.png` — visual dashboards
   - `outputs/*.json` / `*.txt` — teacher & administrator reports
   - `logs/platform.log` — full execution log
   - `student_analytics.db` — SQLite database (browse with any SQLite client)

## Using Your Own Data

Provide CSV or JSON files with these columns and import them via `DataHandler`:

| File                    | Required columns |
|-------------------------|-------------------|
| departments.csv         | dept_id, name, head_of_department |
| courses.csv              | course_id, name, department_id, credits, max_marks |
| students.csv              | student_id, name, department_id, class_section, enrollment_year, email, guardian_contact |
| exam_records.csv         | student_id, course_id, exam_type, marks_obtained, max_marks, exam_date |
| attendance_records.csv   | student_id, course_id, session_date, status, participation_score |

```python
from database import DatabaseManager
from data_handler import DataHandler

db = DatabaseManager("student_analytics.db")
handler = DataHandler(db)
handler.import_students("data/students.csv")
handler.import_exam_records("data/exam_records.csv")
# ... etc
```

## Extending

- **Prediction model**: `AnalyticsEngine.predict_at_risk_ml()` already trains a simple logistic
  regression on avg score / attendance / participation — swap in a richer model or more features.
- **AI academic advisor**: wire `RecommendationEngine` output into an LLM prompt to turn the
  structured recommendations into a conversational advisor.
- **Web frontend**: `report_generator.py` produces JSON that maps directly onto REST endpoints
  (e.g. with Flask/FastAPI) for a dashboard UI.

## Design Notes

- **OOP**: domain entities (`Student`, `Course`, `ExamRecord`, `AttendanceRecord`, `Department`) are
  dataclasses with validation in `__post_init__`, keeping invalid data out of the system early.
- **Separation of concerns**: persistence (`database.py`), file I/O (`data_handler.py`), computation
  (`analytics.py`), and presentation (`visualization.py`, `report_generator.py`) are fully decoupled —
  each can be tested or swapped independently.
- **Error handling**: a custom exception hierarchy (`exceptions.py`) makes failures specific and
  catchable (`DataValidationError`, `DatabaseError`, `InsufficientDataError`, etc.) instead of bare `Exception`.
- **Logging**: every module logs through a shared `logger_config.py` to both console and
  `logs/platform.log` for auditability.
