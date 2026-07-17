"""
report_generator.py
--------------------
ReportGenerator: assembles analytics + recommendations into
human-readable reports for two audiences:

    - Teacher report: class-level performance, at-risk students in
      their class, and per-student recommendations.
    - Administrator report: institution-wide overview, department
      comparisons, and aggregate at-risk statistics.

Reports are produced as structured dicts (JSON-exportable) and as
plain-text summaries suitable for printing/emailing.
"""

from datetime import datetime

import pandas as pd

from analytics import AnalyticsEngine
from recommender import RecommendationEngine
from exceptions import InsufficientDataError
from logger_config import get_logger

logger = get_logger(__name__)


class ReportGenerator:
    def __init__(self, analytics: AnalyticsEngine, recommender: RecommendationEngine):
        self.analytics = analytics
        self.recommender = recommender

    # ---------------------------------------------------------------
    # Teacher-facing report
    # ---------------------------------------------------------------
    def generate_teacher_report(self, department_id: str, class_section: str) -> dict:
        perf = self.analytics.student_performance_summary()
        class_perf = perf[
            (perf["department_id"] == department_id) & (perf["class_section"] == class_section)
        ]

        try:
            at_risk = self.analytics.identify_at_risk_students()
            class_at_risk = at_risk[
                (at_risk["department_id"] == department_id) & (at_risk["class_section"] == class_section)
            ]
        except InsufficientDataError:
            class_at_risk = pd.DataFrame()

        student_details = []
        for _, row in class_perf.iterrows():
            try:
                recs = self.recommender.recommend_for_student(row["student_id"])
            except InsufficientDataError:
                recs = []
            student_details.append({
                "student_id": row["student_id"],
                "name": row["name"],
                "avg_percentage": row["avg_percentage"],
                "exams_taken": int(row["exams_taken"]),
                "recommendations": recs,
            })

        report = {
            "report_type": "Teacher Report",
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "department_id": department_id,
            "class_section": class_section,
            "class_average_percentage": round(class_perf["avg_percentage"].mean(), 2) if not class_perf.empty else None,
            "student_count": len(class_perf),
            "at_risk_count": len(class_at_risk),
            "at_risk_students": class_at_risk.to_dict(orient="records") if not class_at_risk.empty else [],
            "students": student_details,
        }
        logger.info(f"Generated teacher report for {department_id}/{class_section}")
        return report

    # ---------------------------------------------------------------
    # Administrator-facing report
    # ---------------------------------------------------------------
    def generate_admin_report(self) -> dict:
        dept_comparison = self.analytics.compare_by_department()
        class_comparison = self.analytics.compare_by_class()

        try:
            at_risk = self.analytics.identify_at_risk_students()
            risk_by_dept = at_risk.groupby("department_id").size().to_dict()
            risk_summary = {
                "total_at_risk": len(at_risk),
                "high_risk": int((at_risk["risk_level"] == "High").sum()),
                "medium_risk": int((at_risk["risk_level"] == "Medium").sum()),
                "by_department": risk_by_dept,
            }
        except InsufficientDataError:
            risk_summary = {"total_at_risk": 0, "high_risk": 0, "medium_risk": 0, "by_department": {}}

        try:
            att = self.analytics.attendance_summary()
            institution_attendance_rate = round(att["attendance_rate"].mean(), 2)
        except InsufficientDataError:
            institution_attendance_rate = None

        report = {
            "report_type": "Administrator Report",
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "department_comparison": dept_comparison.to_dict(orient="records"),
            "class_comparison": class_comparison.to_dict(orient="records"),
            "institution_avg_attendance_rate": institution_attendance_rate,
            "at_risk_summary": risk_summary,
        }
        logger.info("Generated administrator report.")
        return report

    # ---------------------------------------------------------------
    # Plain-text rendering (for printing/emailing)
    # ---------------------------------------------------------------
    @staticmethod
    def render_teacher_report_text(report: dict) -> str:
        lines = [
            f"TEACHER REPORT — {report['department_id']} / {report['class_section']}",
            f"Generated: {report['generated_at']}",
            "=" * 60,
            f"Class Average: {report['class_average_percentage']}%",
            f"Students: {report['student_count']} | At-Risk: {report['at_risk_count']}",
            "-" * 60,
        ]
        for s in report["students"]:
            lines.append(f"\n{s['name']} ({s['student_id']}) - Avg: {s['avg_percentage']}% "
                          f"[{s['exams_taken']} exams]")
            for r in s["recommendations"]:
                lines.append(f"    - {r}")
        return "\n".join(lines)

    @staticmethod
    def render_admin_report_text(report: dict) -> str:
        lines = [
            "ADMINISTRATOR REPORT",
            f"Generated: {report['generated_at']}",
            "=" * 60,
            f"Institution Avg Attendance Rate: {report['institution_avg_attendance_rate']}%",
            "",
            "Department Comparison:",
        ]
        for d in report["department_comparison"]:
            lines.append(f"  {d['department_id']}: {d['avg_percentage']}% "
                         f"({d['students_count']} students, {d['exams_recorded']} exams)")

        lines.append("\nAt-Risk Summary:")
        rs = report["at_risk_summary"]
        lines.append(f"  Total: {rs['total_at_risk']} | High: {rs['high_risk']} | Medium: {rs['medium_risk']}")
        for dept, count in rs["by_department"].items():
            lines.append(f"    {dept}: {count} at-risk students")

        return "\n".join(lines)
