"""
recommender.py
---------------
RecommendationEngine: turns analytics output into human-readable,
personalized improvement recommendations for individual students,
and simple attendance risk alerts for educators.

This is a rule-based recommender (transparent and explainable, which
matters for an educational context) rather than a black-box model.
"""

from typing import List

import pandas as pd

from analytics import AnalyticsEngine
from exceptions import InsufficientDataError
from logger_config import get_logger

logger = get_logger(__name__)


class RecommendationEngine:
    def __init__(self, analytics: AnalyticsEngine):
        self.analytics = analytics

    def _weakest_courses(self, student_id: str, n: int = 2) -> pd.DataFrame:
        exams = self.analytics._exam_df()
        student_exams = exams[exams["student_id"] == student_id]
        by_course = student_exams.groupby("course_id")["percentage"].mean().sort_values()
        return by_course.head(n)

    def recommend_for_student(self, student_id: str) -> List[str]:
        """Generate a list of personalized, actionable recommendations."""
        recommendations = []

        perf = self.analytics.student_performance_summary()
        row = perf[perf["student_id"] == student_id]
        if row.empty:
            raise InsufficientDataError(f"No performance data for student '{student_id}'.")
        row = row.iloc[0]

        avg_pct = row["avg_percentage"]

        # Academic performance based advice
        if avg_pct < 50:
            recommendations.append(
                "Overall performance is critically low. Recommend immediate one-on-one "
                "tutoring sessions and a personalized remedial study plan."
            )
        elif avg_pct < 60:
            recommendations.append(
                "Performance is below the passing comfort zone. Suggest weekly check-ins "
                "with a subject mentor and targeted practice in weaker topics."
            )
        elif avg_pct < 75:
            recommendations.append(
                "Solid foundation but room to grow. Encourage additional practice problems "
                "and peer study groups to push into the top performance band."
            )
        else:
            recommendations.append(
                "Strong academic performance. Consider advanced/enrichment material or "
                "peer-mentoring opportunities to keep the student challenged."
            )

        # Weakest-subject specific advice
        weak = self._weakest_courses(student_id)
        for course_id, pct in weak.items():
            if pct < 60:
                recommendations.append(
                    f"Focus area: '{course_id}' (avg {pct:.1f}%). Recommend extra practice "
                    f"sessions, supplementary resources, or a subject-specific tutor."
                )

        # Attendance-based advice
        try:
            att = self.analytics.attendance_summary()
            att_row = att[att["student_id"] == student_id]
            if not att_row.empty:
                rate = att_row.iloc[0]["attendance_rate"]
                participation = att_row.iloc[0]["avg_participation"]
                if rate < 75:
                    recommendations.append(
                        f"Attendance rate is {rate:.1f}%, below the healthy threshold. "
                        f"Recommend a conversation with the student/guardian to identify "
                        f"and address barriers to regular attendance."
                    )
                if pd.notna(participation) and participation < 5:
                    recommendations.append(
                        f"In-class participation is low (avg {participation:.1f}/10). "
                        f"Encourage more active engagement through discussion-based activities."
                    )
        except InsufficientDataError:
            pass

        return recommendations

    def attendance_risk_alerts(self, threshold: float = 75.0) -> pd.DataFrame:
        """Return a DataFrame of students whose attendance rate triggers an alert."""
        att = self.analytics.attendance_summary()
        alerts = att[att["attendance_rate"] < threshold].copy()
        alerts["alert_message"] = alerts.apply(
            lambda r: f"{r['name']} ({r['student_id']}) attendance at {r['attendance_rate']}% "
                      f"- below {threshold}% threshold.",
            axis=1,
        )
        return alerts.reset_index(drop=True)
