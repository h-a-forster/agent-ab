"""Plain-text rendering of a standings table."""

COLUMNS = "{pos:>3}  {team:<{width}}  {p:>2} {w:>2} {d:>2} {l:>2} {gf:>3} {ga:>3} {gd:>4} {pts:>4}  {form}"


def _line(width, **cells):
    return COLUMNS.format(width=width, **cells).rstrip()


def render_table(rows):
    """Render ``rows`` (already ranked) as text, one line per row after a header.

    Every line is right-stripped and ends with ``\\n``. The team column is as wide as the
    longest team name (at least 4).
    """
    width = max([4] + [len(row.team) for row in rows])
    header = _line(width, pos="Pos", team="Team", p="P", w="W", d="D", l="L",
                   gf="GF", ga="GA", gd="GD", pts="Pts", form="Form")
    lines = [header]
    previous = None
    for row in rows:
        if previous is not None and row.group != previous.group:
            lines.append("-" * len(header))
        previous = row
        pts = f"{row.points}*" if row.deducted > 0 else row.points
        lines.append(_line(
            width,
            pos=row.position,
            team=row.team,
            p=row.played,
            w=row.won,
            d=row.drawn,
            l=row.lost,
            gf=row.goals_for,
            ga=row.goals_against,
            gd=f"{row.goal_difference:+d}",
            pts=pts,
            form=row.form,
        ))
    for row in rows:
        if row.deducted > 0:
            noun = "point" if row.deducted == 1 else "points"
            lines.append(f"* {row.team}: {row.deducted} {noun} deducted")
    return "".join(line + "\n" for line in lines)
