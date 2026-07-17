"""
analytics.py
------------
AnalyticsEngine: the analytical brain of the platform. Uses pandas to:

    - Compute per-student performance summaries
    - Analyze examination trends over time
    - Track attendance / participation rates
    - Identify at-risk students (rule-based + optional ML model)
    - Compare performance across classes and departments

All methods return pandas DataFrames or plain dicts so callers
(reports, visualization, CLI) can format them however they like.
"""

from typing import Optional

import pandas as pd

from database import DatabaseManager
from exceptions import InsufficientDataError
from logger_config import get_logger

logger = get_logger(__name__)


class AnalyticsEngine:
    # Configurable risk thresholds
    RISK_SCORE_THRESHOLD = 60.0      # avg percentage below this -> academic risk
    RISK_ATTENDANCE_THRESHOLD = 75.0  # attendance % below this -> attendance risk

    def __init__(self, db: DatabaseManager):
        self.db = db

    # ---------------------------------------------------------------
    # Core data assembly
    # ---------------------------------------------------------------
    def _exam_df(self) -> pd.DataFrame:
        df = self.db.get_exam_records_df()
        if df.empty:
            raise InsufficientDataError("No exam records available for analysis.")
        df["percentage"] = (df["marks_obtained"] / df["max_marks"]) * 100
        return df

    def _attendance_df(self) -> pd.DataFrame:
        df = self.db.get_attendance_df()
        if df.empty:
            raise InsufficientDataError("No attendance records available for analysis.")
        df["is_present"] = df["status"].isin(["Present", "Late"]).astype(int)
        return df

    def _students_df(self) -> pd.DataFrame:
        df = self.db.get_students_df()
        if df.empty:
            raise InsufficientDataError("No students registered.")
        return df

    # ---------------------------------------------------------------
    # Per-student performance
    # ---------------------------------------------------------------
    def student_performance_summary(self) -> pd.DataFrame:
        """Average percentage, best/worst subject, exam count per student."""
        exams = self._exam_df()
        students = self._students_df()

        summary = exams.groupby("student_id").agg(
            avg_percentage=("percentage", "mean"),
            exams_taken=("percentage", "count"),
            best_score=("percentage", "max"),
            worst_score=("percentage", "min"),
        ).reset_index()

        summary["avg_percentage"] = summary["avg_percentage"].round(2)
        merged = summary.merge(
            students[["student_id", "name", "department_id", "class_section"]],
            on="student_id", how="left",
        )
        return merged.sort_values("avg_percentage", ascending=False).reset_index(drop=True)

    def exam_trend_by_student(self, student_id: str) -> pd.DataFrame:
        """Chronological exam performance trend for a single student."""
        exams = self._exam_df()
        student_exams = exams[exams["student_id"] == student_id].copy()
        if student_exams.empty:
            raise InsufficientDataError(f"No exam records for student '{student_id}'.")
        student_exams["exam_date"] = pd.to_datetime(student_exams["exam_date"])
        return student_exams.sort_values("exam_date")[
            ["exam_date", "course_id", "exam_type", "percentage"]
        ].reset_index(drop=True)

    def course_trend(self) -> pd.DataFrame:
        """Average class-wide percentage per course over time (by exam_date)."""
        exams = self._exam_df()
        exams["exam_date"] = pd.to_datetime(exams["exam_date"])
        trend = exams.groupby(["course_id", "exam_date"]).agg(
            avg_percentage=("percentage", "mean"),
            students_count=("student_id", "nunique"),
        ).reset_index().sort_values(["course_id", "exam_date"])
        trend["avg_percentage"] = trend["avg_percentage"].round(2)
        return trend

    # ---------------------------------------------------------------
    # Attendance & participation
    # ---------------------------------------------------------------
    def attendance_summary(self) -> pd.DataFrame:
        """Per-student attendance rate and average participation score."""
        att = self._attendance_df()
        students = self._students_df()

        summary = att.groupby("student_id").agg(
            sessions_total=("status", "count"),
            sessions_present=("is_present", "sum"),
            avg_participation=("participation_score", "mean"),
        ).reset_index()

        summary["attendance_rate"] = (
            summary["sessions_present"] / summary["sessions_total"] * 100
        ).round(2)
        summary["avg_participation"] = summary["avg_participation"].round(2)

        merged = summary.merge(
            students[["student_id", "name", "department_id", "class_section"]],
            on="student_id", how="left",
        )
        return merged.sort_values("attendance_rate").reset_index(drop=True)

    # ---------------------------------------------------------------
    # Class / department comparisons
    # ---------------------------------------------------------------
    def compare_by_class(self) -> pd.DataFrame:
        exams = self._exam_df()
        students = self._students_df()
        merged = exams.merge(students[["student_id", "class_section", "department_id"]],
                              on="student_id", how="left")
        result = merged.groupby(["department_id", "class_section"]).agg(
            avg_percentage=("percentage", "mean"),
            students_count=("student_id", "nunique"),
            exams_recorded=("percentage", "count"),
        ).reset_index()
        result["avg_percentage"] = result["avg_percentage"].round(2)
        return result.sort_values("avg_percentage", ascending=False).reset_index(drop=True)

    def compare_by_department(self) -> pd.DataFrame:
        exams = self._exam_df()
        students = self._students_df()
        merged = exams.merge(students[["student_id", "department_id"]], on="student_id", how="left")
        result = merged.groupby("department_id").agg(
            avg_percentage=("percentage", "mean"),
            students_count=("student_id", "nunique"),
            exams_recorded=("percentage", "count"),
        ).reset_index()
        result["avg_percentage"] = result["avg_percentage"].round(2)
        return result.sort_values("avg_percentage", ascending=False).reset_index(drop=True)

    # ---------------------------------------------------------------
    # At-risk identification
    # ---------------------------------------------------------------
    def identify_at_risk_students(self) -> pd.DataFrame:
        """
        Rule-based risk detection combining academic performance and
        attendance. A student is flagged if either:
            - average exam percentage < RISK_SCORE_THRESHOLD, or
            - attendance rate < RISK_ATTENDANCE_THRESHOLD

        Returns a DataFrame with a 'risk_level' column: High / Medium / Low.
        """
        perf = self.student_performance_summary()[
            ["student_id", "name", "department_id", "class_section", "avg_percentage"]
        ]

        try:
            att = self.attendance_summary()[["student_id", "attendance_rate", "avg_participation"]]
            merged = perf.merge(att, on="student_id", how="left")
        except InsufficientDataError:
            logger.warning("No attendance data found; risk scoring will use academic performance only.")
            merged = perf.copy()
            merged["attendance_rate"] = 100.0
            merged["avg_participation"] = None

        merged["attendance_rate"] = merged["attendance_rate"].fillna(100.0)

        def classify(row):
            academic_risk = row["avg_percentage"] < self.RISK_SCORE_THRESHOLD
            attendance_risk = row["attendance_rate"] < self.RISK_ATTENDANCE_THRESHOLD
            if academic_risk and attendance_risk:
                return "High"
            elif academic_risk or attendance_risk:
                return "Medium"
            else:
                return "Low"

        merged["risk_level"] = merged.apply(classify, axis=1)
        at_risk = merged[merged["risk_level"] != "Low"].copy()
        return at_risk.sort_values(
            by=["risk_level", "avg_percentage"], ascending=[True, True]
        ).reset_index(drop=True)

    # ---------------------------------------------------------------
    # Optional advanced feature: simple ML-based success prediction
    # ---------------------------------------------------------------
    def predict_at_risk_ml(self) -> Optional[pd.DataFrame]:
        """
        Lightweight logistic-regression risk predictor trained on
        current avg_percentage / attendance_rate / avg_participation
        features, using the rule-based label as ground truth.
        This demonstrates the 'student success prediction model'
        optional feature without requiring an external labeled dataset.
        Returns None if there isn't enough data to train on.
        """
        try:
            from sklearn.linear_model import LogisticRegression
        except ImportError:
            logger.warning("scikit-learn not available; skipping ML prediction.")
            return None

        risk_df = self.identify_at_risk_students()
        perf = self.student_performance_summary()

        try:
            att = self.attendance_summary()[["student_id", "attendance_rate", "avg_participation"]]
            base = perf.merge(att, on="student_id", how="left")
        except InsufficientDataError:
            base = perf.copy()
            base["attendance_rate"] = 100.0
            base["avg_participation"] = 5.0

        base["attendance_rate"] = base["attendance_rate"].fillna(100.0)
        base["avg_participation"] = base["avg_participation"].fillna(5.0)
        base["label"] = base["student_id"].isin(risk_df["student_id"]).astype(int)

        if base["label"].nunique() < 2 or len(base) < 6:
            logger.info("Not enough class variety/data to train ML risk model; skipping.")
            return None

        X = base[["avg_percentage", "attendance_rate", "avg_participation"]]
        y = base["label"]

        model = LogisticRegression()
        model.fit(X, y)
        base["ml_risk_probability"] = (model.predict_proba(X)[:, 1] * 100).round(1)

        return base[["student_id", "name", "avg_percentage", "attendance_rate",
                      "ml_risk_probability"]].sort_values("ml_risk_probability", ascending=False).reset_index(drop=True)
