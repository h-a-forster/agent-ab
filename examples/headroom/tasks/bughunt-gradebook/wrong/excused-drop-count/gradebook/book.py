"""The Gradebook: categories, assignments, students and scores."""

from dataclasses import dataclass
from datetime import datetime

from .errors import DuplicateName, InvalidValue, UnknownName
from .lateness import late_days, penalised_points
from .numbers import HUNDRED, ZERO, round2, to_decimal
from .scale import DEFAULT_SCALE, GradingScale


@dataclass(frozen=True)
class Category:
    name: str
    weight: object
    drop_lowest: int
    late_penalty: object
    max_late_days: int


@dataclass(frozen=True)
class Assignment:
    name: str
    category: str
    points: object
    due: object


@dataclass(frozen=True)
class Score:
    points: object
    submitted: object
    excused: bool


def _check_name(name, what):
    if not isinstance(name, str) or not name.strip():
        raise InvalidValue(f"{what} name must be a non-empty string")


def _check_count(value, what):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise InvalidValue(f"{what} must be a non-negative int")


class Gradebook:
    def __init__(self, scale=None):
        if scale is None:
            scale = DEFAULT_SCALE
        if not isinstance(scale, GradingScale):
            raise InvalidValue("scale must be a GradingScale")
        self.scale = scale
        self._categories = {}
        self._assignments = {}
        self._students = []
        self._scores = {}

    # ----------------------------------------------------------------- setup
    def add_category(self, name, weight, drop_lowest=0, late_penalty=10, max_late_days=5):
        _check_name(name, "category")
        if name in self._categories:
            raise DuplicateName(name)
        weight = to_decimal(weight, "weight")
        if weight <= ZERO:
            raise InvalidValue("weight must be positive")
        _check_count(drop_lowest, "drop_lowest")
        late_penalty = to_decimal(late_penalty, "late_penalty")
        if not ZERO <= late_penalty <= HUNDRED:
            raise InvalidValue("late_penalty must be between 0 and 100")
        _check_count(max_late_days, "max_late_days")
        self._categories[name] = Category(name, weight, drop_lowest, late_penalty, max_late_days)

    def add_assignment(self, name, category, points, due=None):
        _check_name(name, "assignment")
        if name in self._assignments:
            raise DuplicateName(name)
        if category not in self._categories:
            raise UnknownName(category)
        points = to_decimal(points, "points")
        if points <= ZERO:
            raise InvalidValue("points possible must be positive")
        if due is not None and not isinstance(due, datetime):
            raise InvalidValue("due must be a datetime or None")
        self._assignments[name] = Assignment(name, category, points, due)

    def add_student(self, student):
        _check_name(student, "student")
        if student in self._students:
            raise DuplicateName(student)
        self._students.append(student)

    def record(self, student, assignment, points, submitted=None, excused=False):
        if student not in self._students:
            raise UnknownName(student)
        if assignment not in self._assignments:
            raise UnknownName(assignment)
        if not isinstance(excused, bool):
            raise InvalidValue("excused must be a bool")
        if submitted is not None and not isinstance(submitted, datetime):
            raise InvalidValue("submitted must be a datetime or None")
        if excused:
            if points is not None:
                raise InvalidValue("an excused score has no points")
        else:
            points = to_decimal(points, "points")
            if points < ZERO:
                raise InvalidValue("points must not be negative")
        self._scores[(student, assignment)] = Score(points, submitted, excused)

    def clear(self, student, assignment):
        if (student, assignment) not in self._scores:
            raise UnknownName((student, assignment))
        del self._scores[(student, assignment)]

    # ---------------------------------------------------------------- lookup
    @property
    def students(self):
        return list(self._students)

    @property
    def categories(self):
        return list(self._categories)

    @property
    def assignments(self):
        return list(self._assignments)

    def category_assignments(self, category):
        if category not in self._categories:
            raise UnknownName(category)
        return [a.name for a in self._assignments.values() if a.category == category]

    def _student(self, student):
        if student not in self._students:
            raise UnknownName(student)

    def _assignment(self, assignment):
        try:
            return self._assignments[assignment]
        except KeyError:
            raise UnknownName(assignment) from None

    def _category(self, category):
        try:
            return self._categories[category]
        except KeyError:
            raise UnknownName(category) from None

    # ------------------------------------------------------------ per score
    def late_days(self, student, assignment):
        self._student(student)
        a = self._assignment(assignment)
        score = self._scores.get((student, assignment))
        if score is None or score.excused:
            return 0
        return late_days(score.submitted, a.due)

    def effective_points(self, student, assignment):
        self._student(student)
        a = self._assignment(assignment)
        score = self._scores.get((student, assignment))
        if score is None or score.excused:
            return None
        cat = self._categories[a.category]
        days = late_days(score.submitted, a.due)
        return penalised_points(score.points, a.points, days, cat.late_penalty, cat.max_late_days)

    def is_excused(self, student, assignment):
        self._student(student)
        self._assignment(assignment)
        score = self._scores.get((student, assignment))
        return score is not None and score.excused

    # --------------------------------------------------------- per category
    def _graded(self, student, category):
        """Assignments of ``category`` that have a score for ``student``, in added order."""
        return [name for name in self.category_assignments(category)
                if (student, name) in self._scores]

    def dropped(self, student, category):
        self._student(student)
        cat = self._category(category)
        graded = self._graded(student, category)
        count = min(cat.drop_lowest, len(graded) - 1)
        if count <= 0:
            return []
        candidates = [name for name in graded if not self._scores[(student, name)].excused]
        ranked = sorted(candidates, key=lambda name: self.effective_points(student, name)
                        / self._assignments[name].points)
        chosen = set(ranked[:count])
        return [name for name in candidates if name in chosen]

    def category_percent(self, student, category):
        self._student(student)
        self._category(category)
        graded = self._graded(student, category)
        if not graded:
            return None
        drop = set(self.dropped(student, category))
        earned = possible = ZERO
        for name in graded:
            if name in drop or self._scores[(student, name)].excused:
                continue
            earned += self.effective_points(student, name)
            possible += self._assignments[name].points
        if possible == ZERO:
            return None
        return earned * HUNDRED / possible

    # -------------------------------------------------------------- overall
    def _raw_final(self, student):
        self._student(student)
        total = weights = ZERO
        for cat in self._categories.values():
            pct = self.category_percent(student, cat.name)
            if pct is None:
                continue
            total += cat.weight * pct
            weights += cat.weight
        if weights == ZERO:
            return None
        return total / weights

    def final_percent(self, student):
        raw = self._raw_final(student)
        return None if raw is None else round2(raw)

    def letter(self, student):
        final = self.final_percent(student)
        return None if final is None else self.scale.letter_for(final)
