"""
models.py
---------
Core domain (OOP) classes for the Student Analytics Platform:

    Student           -> a learner enrolled in the institution
    Department        -> an academic department (groups courses/students)
    Course            -> a subject/course offered within a department
    ExamRecord        -> a single exam/assessment score for a student
    AttendanceRecord  -> a single day's attendance entry for a student

These classes are intentionally lightweight (data + validation +
convenience methods) and are used both directly and as the objects the
DatabaseManager persists / reconstructs.
"""

from dataclasses import dataclass, field
from datetime import date
from typing import Optional

from exceptions import DataValidationError


@dataclass
class Department:
    dept_id: str
    name: str
    head_of_department: str = ""

    def __post_init__(self):
        if not self.name.strip():
            raise DataValidationError("Department name cannot be empty.")


@dataclass
class Course:
    course_id: str
    name: str
    department_id: str
    credits: int = 3
    max_marks: float = 100.0

    def __post_init__(self):
        if self.credits <= 0:
            raise DataValidationError(f"Course '{self.name}' must have positive credits.")
        if self.max_marks <= 0:
            raise DataValidationError(f"Course '{self.name}' must have positive max_marks.")


@dataclass
class Student:
    student_id: str
    name: str
    department_id: str
    class_section: str
    enrollment_year: int
    email: str = ""
    guardian_contact: str = ""

    def __post_init__(self):
        if not self.student_id.strip():
            raise DataValidationError("Student must have a non-empty student_id.")
        if not self.name.strip():
            raise DataValidationError(f"Student {self.student_id} must have a name.")
        current_year = date.today().year
        if self.enrollment_year > current_year:
            raise DataValidationError(
                f"Student {self.student_id}: enrollment_year cannot be in the future."
            )

    def __str__(self):
        return f"{self.name} ({self.student_id}) - {self.department_id}/{self.class_section}"


@dataclass
class ExamRecord:
    record_id: Optional[int]
    student_id: str
    course_id: str
    exam_type: str          # e.g. 'Midterm', 'Final', 'Quiz', 'Assignment'
    marks_obtained: float
    max_marks: float
    exam_date: str          # ISO format 'YYYY-MM-DD'

    def __post_init__(self):
        if self.max_marks <= 0:
            raise DataValidationError("max_marks must be positive.")
        if not (0 <= self.marks_obtained <= self.max_marks):
            raise DataValidationError(
                f"marks_obtained ({self.marks_obtained}) out of valid range "
                f"[0, {self.max_marks}] for student {self.student_id}."
            )

    @property
    def percentage(self) -> float:
        return round((self.marks_obtained / self.max_marks) * 100, 2)

    @property
    def grade(self) -> str:
        pct = self.percentage
        if pct >= 90:
            return "A+"
        elif pct >= 80:
            return "A"
        elif pct >= 70:
            return "B"
        elif pct >= 60:
            return "C"
        elif pct >= 50:
            return "D"
        else:
            return "F"


@dataclass
class AttendanceRecord:
    record_id: Optional[int]
    student_id: str
    course_id: str
    session_date: str    # ISO format 'YYYY-MM-DD'
    status: str           # 'Present', 'Absent', 'Late', 'Excused'
    participation_score: float = 0.0   # 0-10 scale, in-class participation

    VALID_STATUSES = {"Present", "Absent", "Late", "Excused"}

    def __post_init__(self):
        if self.status not in self.VALID_STATUSES:
            raise DataValidationError(
                f"Invalid attendance status '{self.status}'. "
                f"Must be one of {sorted(self.VALID_STATUSES)}."
            )
        if not (0 <= self.participation_score <= 10):
            raise DataValidationError("participation_score must be between 0 and 10.")

    @property
    def is_present(self) -> bool:
        return self.status in ("Present", "Late")
