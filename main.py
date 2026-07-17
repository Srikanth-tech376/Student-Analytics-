"""
main.py
-------
Entry point that demonstrates the full Student Analytics Platform
workflow end-to-end:

    1. Initialize the database
    2. Import sample data (CSV) via DataHandler
    3. Run analytics (performance, attendance, at-risk detection)
    4. Generate dashboards (charts)
    5. Generate personalized recommendations
    6. Generate teacher & administrator reports (JSON + text)

Run:  python main.py
"""

import os

from database import DatabaseManager
from data_handler import DataHandler
from analytics import AnalyticsEngine
from recommender import RecommendationEngine
from visualization import DashboardGenerator
from report_generator import ReportGenerator
from exceptions import StudentAnalyticsError, InsufficientDataError
from logger_config import get_logger

logger = get_logger("main")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
OUTPUT_DIR = os.path.join(BASE_DIR, "outputs")
CHARTS_DIR = os.path.join(BASE_DIR, "charts")
DB_PATH = os.path.join(BASE_DIR, "student_analytics.db")


def setup_data(db: DatabaseManager):
    handler = DataHandler(db)
    handler.import_departments(os.path.join(DATA_DIR, "departments.csv"))
    handler.import_courses(os.path.join(DATA_DIR, "courses.csv"))
    handler.import_students(os.path.join(DATA_DIR, "students.csv"))
    handler.import_exam_records(os.path.join(DATA_DIR, "exam_records.csv"))
    handler.import_attendance_records(os.path.join(DATA_DIR, "attendance_records.csv"))
    return handler


def run_analytics_section(analytics: AnalyticsEngine):
    print("\n" + "=" * 70)
    print("STUDENT PERFORMANCE SUMMARY (Top 5)")
    print("=" * 70)
    perf = analytics.student_performance_summary()
    print(perf.head(5).to_string(index=False))

    print("\n" + "=" * 70)
    print("DEPARTMENT COMPARISON")
    print("=" * 70)
    print(analytics.compare_by_department().to_string(index=False))

    print("\n" + "=" * 70)
    print("CLASS COMPARISON")
    print("=" * 70)
    print(analytics.compare_by_class().to_string(index=False))

    print("\n" + "=" * 70)
    print("AT-RISK STUDENTS")
    print("=" * 70)
    at_risk = analytics.identify_at_risk_students()
    print(at_risk[["student_id", "name", "avg_percentage", "attendance_rate", "risk_level"]]
          .to_string(index=False))

    print("\n" + "=" * 70)
    print("ML-BASED RISK PREDICTION (optional advanced feature)")
    print("=" * 70)
    ml_pred = analytics.predict_at_risk_ml()
    if ml_pred is not None:
        print(ml_pred.head(5).to_string(index=False))
    else:
        print("Skipped (insufficient data variety to train).")

    return perf, at_risk


def run_dashboard_section(analytics: AnalyticsEngine):
    print("\n" + "=" * 70)
    print("GENERATING DASHBOARDS")
    print("=" * 70)
    dash = DashboardGenerator(analytics, output_dir=CHARTS_DIR)
    charts = dash.generate_full_dashboard()
    for name, path in charts.items():
        print(f"  - {name}: {path}")

    # Individual student trend chart for one sample student
    students_df = analytics.db.get_students_df()
    if not students_df.empty:
        sample_id = students_df.iloc[0]["student_id"]
        try:
            path = dash.student_trend_chart(sample_id)
            print(f"  - trend for {sample_id}: {path}")
        except InsufficientDataError as e:
            logger.warning(str(e))
    return dash


def run_recommendation_section(recommender: RecommendationEngine, analytics: AnalyticsEngine):
    print("\n" + "=" * 70)
    print("SAMPLE PERSONALIZED RECOMMENDATIONS")
    print("=" * 70)
    students_df = analytics.db.get_students_df()
    for student_id in students_df["student_id"].head(3):
        name = students_df[students_df["student_id"] == student_id].iloc[0]["name"]
        print(f"\n{name} ({student_id}):")
        try:
            for rec in recommender.recommend_for_student(student_id):
                print(f"  - {rec}")
        except InsufficientDataError as e:
            print(f"  (no data: {e})")

    print("\n" + "=" * 70)
    print("ATTENDANCE RISK ALERTS")
    print("=" * 70)
    alerts = recommender.attendance_risk_alerts()
    if not alerts.empty:
        for msg in alerts["alert_message"]:
            print(f"  ALERT: {msg}")
    else:
        print("  No attendance risk alerts.")


def run_report_section(reports: ReportGenerator, students_df):
    print("\n" + "=" * 70)
    print("GENERATING REPORTS")
    print("=" * 70)
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # Admin report
    admin_report = reports.generate_admin_report()
    DataHandler.export_json(admin_report, os.path.join(OUTPUT_DIR, "admin_report.json"))
    with open(os.path.join(OUTPUT_DIR, "admin_report.txt"), "w", encoding="utf-8") as f:
        f.write(reports.render_admin_report_text(admin_report))
    print(f"  - Admin report: {OUTPUT_DIR}/admin_report.json / .txt")

    # Teacher report for the first department/class combo found
    sample = students_df.iloc[0]
    dept, section = sample["department_id"], sample["class_section"]
    teacher_report = reports.generate_teacher_report(dept, section)
    fname = f"teacher_report_{dept}_{section}"
    DataHandler.export_json(teacher_report, os.path.join(OUTPUT_DIR, f"{fname}.json"))
    with open(os.path.join(OUTPUT_DIR, f"{fname}.txt"), "w", encoding="utf-8") as f:
        f.write(reports.render_teacher_report_text(teacher_report))
    print(f"  - Teacher report ({dept}/{section}): {OUTPUT_DIR}/{fname}.json / .txt")


def main():
    logger.info("Starting Student Analytics Platform demo run.")
    try:
        db = DatabaseManager(db_path=DB_PATH)
        setup_data(db)

        analytics = AnalyticsEngine(db)
        recommender = RecommendationEngine(analytics)
        reports = ReportGenerator(analytics, recommender)

        run_analytics_section(analytics)
        run_dashboard_section(analytics)
        run_recommendation_section(recommender, analytics)
        run_report_section(reports, db.get_students_df())

        print("\n" + "=" * 70)
        print("DONE. See charts/ and outputs/ directories for generated files.")
        print("=" * 70)

    except StudentAnalyticsError as e:
        logger.error(f"Platform error: {e}")
        print(f"\nERROR: {e}")
    except Exception as e:
        logger.exception(f"Unexpected error: {e}")
        print(f"\nUNEXPECTED ERROR: {e}")


if __name__ == "__main__":
    main()
