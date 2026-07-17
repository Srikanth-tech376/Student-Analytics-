"""
visualization.py
-----------------
DashboardGenerator: builds matplotlib charts for performance
dashboards - department comparisons, class comparisons, at-risk
distribution, individual student trends, and attendance overview.

Charts are saved as PNG files (rather than shown interactively) since
this runs headlessly; a report generator or web frontend can embed
these images.
"""

import os

import matplotlib
matplotlib.use("Agg")  # headless backend
import matplotlib.pyplot as plt

from analytics import AnalyticsEngine
from exceptions import InsufficientDataError
from logger_config import get_logger

logger = get_logger(__name__)

plt.style.use("seaborn-v0_8-whitegrid") if "seaborn-v0_8-whitegrid" in plt.style.available else None


class DashboardGenerator:
    def __init__(self, analytics: AnalyticsEngine, output_dir: str = "charts"):
        self.analytics = analytics
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)

    def _save(self, fig, filename: str) -> str:
        path = os.path.join(self.output_dir, filename)
        fig.savefig(path, dpi=150, bbox_inches="tight")
        plt.close(fig)
        logger.info(f"Saved chart: {path}")
        return path

    def department_comparison_chart(self) -> str:
        df = self.analytics.compare_by_department()
        fig, ax = plt.subplots(figsize=(8, 5))
        bars = ax.bar(df["department_id"], df["avg_percentage"], color="#4C72B0")
        ax.set_title("Average Performance by Department")
        ax.set_xlabel("Department")
        ax.set_ylabel("Average Percentage")
        ax.set_ylim(0, 100)
        ax.bar_label(bars, fmt="%.1f")
        return self._save(fig, "department_comparison.png")

    def class_comparison_chart(self) -> str:
        df = self.analytics.compare_by_class()
        df["label"] = df["department_id"] + " - " + df["class_section"]
        fig, ax = plt.subplots(figsize=(9, 5))
        bars = ax.barh(df["label"], df["avg_percentage"], color="#55A868")
        ax.set_title("Average Performance by Class Section")
        ax.set_xlabel("Average Percentage")
        ax.set_xlim(0, 100)
        ax.bar_label(bars, fmt="%.1f")
        return self._save(fig, "class_comparison.png")

    def at_risk_distribution_chart(self) -> str:
        df = self.analytics.identify_at_risk_students()
        counts = df["risk_level"].value_counts().reindex(["High", "Medium"]).fillna(0)
        fig, ax = plt.subplots(figsize=(6, 5))
        colors = {"High": "#C44E52", "Medium": "#DD8452"}
        ax.bar(counts.index, counts.values, color=[colors[i] for i in counts.index])
        ax.set_title("At-Risk Student Distribution")
        ax.set_ylabel("Number of Students")
        for i, v in enumerate(counts.values):
            ax.text(i, v + 0.1, str(int(v)), ha="center")
        return self._save(fig, "at_risk_distribution.png")

    def student_trend_chart(self, student_id: str) -> str:
        trend = self.analytics.exam_trend_by_student(student_id)
        fig, ax = plt.subplots(figsize=(8, 5))
        ax.plot(trend["exam_date"], trend["percentage"], marker="o", color="#4C72B0")
        ax.axhline(60, color="red", linestyle="--", alpha=0.5, label="Pass threshold (60%)")
        ax.set_title(f"Exam Performance Trend - {student_id}")
        ax.set_xlabel("Exam Date")
        ax.set_ylabel("Percentage")
        ax.set_ylim(0, 100)
        ax.legend()
        fig.autofmt_xdate()
        return self._save(fig, f"trend_{student_id}.png")

    def attendance_overview_chart(self) -> str:
        df = self.analytics.attendance_summary()
        fig, ax = plt.subplots(figsize=(8, 5))
        ax.hist(df["attendance_rate"], bins=10, color="#8172B2", edgecolor="white")
        ax.axvline(75, color="red", linestyle="--", label="Risk threshold (75%)")
        ax.set_title("Attendance Rate Distribution")
        ax.set_xlabel("Attendance Rate (%)")
        ax.set_ylabel("Number of Students")
        ax.legend()
        return self._save(fig, "attendance_overview.png")

    def performance_vs_attendance_scatter(self) -> str:
        perf = self.analytics.student_performance_summary()
        att = self.analytics.attendance_summary()
        merged = perf.merge(att[["student_id", "attendance_rate"]], on="student_id", how="inner")
        fig, ax = plt.subplots(figsize=(8, 6))
        ax.scatter(merged["attendance_rate"], merged["avg_percentage"],
                   c=merged["avg_percentage"], cmap="RdYlGn", s=60, edgecolors="black")
        ax.set_title("Performance vs Attendance")
        ax.set_xlabel("Attendance Rate (%)")
        ax.set_ylabel("Average Exam Percentage")
        return self._save(fig, "performance_vs_attendance.png")

    def generate_full_dashboard(self) -> dict:
        """Generate all charts and return a dict of chart name -> file path."""
        charts = {}
        chart_fns = {
            "department_comparison": self.department_comparison_chart,
            "class_comparison": self.class_comparison_chart,
            "at_risk_distribution": self.at_risk_distribution_chart,
            "attendance_overview": self.attendance_overview_chart,
            "performance_vs_attendance": self.performance_vs_attendance_scatter,
        }
        for name, fn in chart_fns.items():
            try:
                charts[name] = fn()
            except InsufficientDataError as e:
                logger.warning(f"Skipped chart '{name}': {e}")
        return charts
