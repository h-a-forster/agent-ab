"""Class-wide summaries and CSV export."""

from .numbers import fmt2, mean, median, round2


def class_report(gb):
    finals = {s: gb.final_percent(s) for s in gb.students}
    graded = sorted((s for s in gb.students if finals[s] is not None),
                    key=lambda s: (-finals[s], s))
    ungraded = sorted(s for s in gb.students if finals[s] is None)
    rows = [(s, finals[s], gb.letter(s)) for s in graded]
    rows += [(s, None, None) for s in ungraded]
    distribution = {letter: 0 for letter in gb.scale.letters}
    for s in graded:
        distribution[gb.scale.letter_for(gb._raw_final(s))] += 1
    values = [finals[s] for s in graded]
    return {
        "students": rows,
        "mean": round2(mean(values)) if values else None,
        "median": round2(median(values)) if values else None,
        "distribution": distribution,
    }


def _cell(gb, student, assignment):
    if gb.is_excused(student, assignment):
        return "EX"
    points = gb.effective_points(student, assignment)
    return "" if points is None else fmt2(points)


def export_csv(gb):
    lines = [",".join(["student", *gb.assignments, "final", "letter"])]
    for s in gb.students:
        final = gb.final_percent(s)
        cells = [_cell(gb, s, a) for a in gb.assignments]
        lines.append(",".join([s, *cells, "" if final is None else fmt2(final), gb.letter(s) or ""]))
    return "\n".join(lines) + "\n"
