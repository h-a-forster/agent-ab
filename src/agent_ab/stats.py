"""Statistics for agent-ab: interval estimates, paired tests and the run analysis.

Design notes. Tasks are the unit of replication: repeats of one task under one arm share the
same prompt, repository and check, so their outcomes are correlated. Treating every trial as
independent would overstate precision. Hence pass rates are task-macro means with a cluster
(task-level) bootstrap, and arms are compared with paired statistics over per-task differences
(a bootstrap CI and a sign-flip permutation test). Everything is stdlib-only and deterministic
for a given seed.

The names in ``__all__`` are a stable public API (see ``docs/api.md``): studies import them
instead of copying. Their contracts: inputs are finite numbers (NaN or infinity raises
``ValueError``); empty input gives a NaN p-value or an all-None ``Interval``; one paired unit
gives the estimate with None bounds; ``rng`` is a ``random.Random``, an int or str seed, or None
(seed 0), so results are reproducible.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from statistics import NormalDist, fmean

from .model import (
    Analysis,
    ArmEnvironment,
    ArmSummary,
    Comparison,
    Interval,
    TaskCell,
    TrialRecord,
)
from .store import _cost, breach_counts, is_done, sane_cost, stored_max_retries

__all__ = [
    "Interval",
    "Paired",
    "PairedSummary",
    "bootstrap_mean_ci",
    "holm",
    "pair_by_task",
    "paired_bootstrap_diff",
    "paired_ratio_ci",
    "paired_summary",
    "paired_swap_test",
    "sign_flip_test",
    "wilson_interval",
]

# Exact enumeration of 2**16 sign patterns is cheap; beyond that, Monte Carlo.
_EXACT_MAX_NONZERO = 16
# Absolute tolerance when comparing permutation statistics, so float noise in summation order
# never excludes the observed pattern (or its mirror image) from the count.
_TIE_TOL = 1e-12
# Below this many paired tasks the percentile bootstrap tends to undercover (too-narrow
# intervals); an audit measured 0.87-0.93 coverage for a nominal 95% CI at about 10 tasks.
_FEW_TASKS = 20
# Share of ratio resamples skipped for a zero denominator above which the interval is flagged.
_MAX_SKIPPED_FRACTION = 0.05

RngLike = random.Random | int | str | None


def _finite(values: Iterable[float | int], what: str = "values") -> list[float]:
    out = [float(v) for v in values]
    if not all(math.isfinite(v) for v in out):
        raise ValueError(f"{what} must be finite numbers (no NaN or infinity)")
    return out


def _check_alpha(alpha: float) -> float:
    if isinstance(alpha, bool) or not isinstance(alpha, (int, float)):
        raise ValueError(f"alpha must be a number between 0 and 1, got {alpha!r}")
    a = float(alpha)
    if not math.isfinite(a) or not 0 < a < 1:
        raise ValueError(f"alpha must be between 0 and 1, got {alpha!r}")
    return a


def _check_positive_int(value: int, what: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{what} must be a positive integer, got {value!r}")
    return value


def _rng(rng: RngLike) -> random.Random:
    if isinstance(rng, random.Random):
        return rng
    return random.Random(0 if rng is None else rng)


def _quantile(sorted_values: Sequence[float], q: float) -> float:
    """Linear-interpolation quantile (the common "type 7" definition)."""
    n = len(sorted_values)
    if n == 1:
        return sorted_values[0]
    pos = q * (n - 1)
    lo = math.floor(pos)
    hi = min(lo + 1, n - 1)
    frac = pos - lo
    return sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * frac


def _percentile_interval(estimate: float, stats: list[float], alpha: float) -> Interval:
    if not stats:
        return Interval(estimate, None, None)
    stats.sort()
    return Interval(estimate, _quantile(stats, alpha / 2), _quantile(stats, 1 - alpha / 2))


def _bootstrap_counted(
    n: int,
    statistic: Callable[[list[int]], float | None],
    estimate: float,
    *,
    n_boot: int,
    alpha: float,
    rng: RngLike,
) -> tuple[Interval, float]:
    """Percentile bootstrap over ``n`` resampling units (indices).

    Returns the interval and the fraction of resamples skipped because the statistic was
    undefined (e.g. a zero denominator). With one unit every resample is identical, so the
    "interval" would be a point that says nothing about uncertainty; bounds are left as None.
    """
    if n < 2:
        return Interval(estimate, None, None), 0.0
    r = _rng(rng)
    population = range(n)
    stats: list[float] = []
    for _ in range(n_boot):
        value = statistic(r.choices(population, k=n))
        if value is not None:  # undefined resamples (e.g. zero denominator) are skipped
            stats.append(value)
    skipped = (n_boot - len(stats)) / n_boot if n_boot > 0 else 0.0
    return _percentile_interval(estimate, stats, alpha), skipped


def _bootstrap(
    n: int,
    statistic: Callable[[list[int]], float | None],
    estimate: float,
    *,
    n_boot: int,
    alpha: float,
    rng: RngLike,
) -> Interval:
    return _bootstrap_counted(n, statistic, estimate, n_boot=n_boot, alpha=alpha, rng=rng)[0]


# --------------------------------------------------------------------------- public helpers


# Standard normal 97.5% quantile to full IEEE-754 float64 precision (scipy.stats.norm.ppf(0.975)).
_Z_95 = 1.959963984540054


def _z_for_alpha(alpha: float) -> float:
    """Two-sided standard normal quantile ``z_{1 - alpha/2}`` to float64 precision."""
    if alpha == 0.05:
        return _Z_95
    x = NormalDist().inv_cdf(1.0 - alpha / 2.0)
    # One Newton step on erfc(x / sqrt(2)) - alpha = 0 trims AS241 rational approximation noise.
    denom = math.sqrt(2.0 / math.pi) * math.exp(-0.5 * x * x)
    if denom > 0.0:
        step = (math.erfc(x / math.sqrt(2.0)) - alpha) / denom
        if math.isfinite(step):
            x += step
    return x


def wilson_interval(
    k: int, n: int, z: float | None = None, *, alpha: float | None = None
) -> tuple[float, float]:
    """Wilson score interval for a binomial proportion ``k / n``.

    Preferred over the normal (Wald) interval because it stays inside [0, 1] and behaves well
    at 0 and n successes. With ``n == 0`` nothing is known, so the full range (0, 1) is returned.
    Pass either ``z`` (default: 95% two-sided quantile ``1.959963984540054``) or ``alpha``
    (e.g. ``alpha=0.01`` for a 99% interval), not both.
    """
    if n < 0 or k < 0 or k > n:
        raise ValueError(f"invalid binomial counts k={k}, n={n}")
    if z is not None and alpha is not None:
        raise ValueError("pass either z or alpha, not both")
    if alpha is not None:
        z_val = _z_for_alpha(_check_alpha(alpha))
    elif z is None:
        z_val = _Z_95
    else:
        if isinstance(z, bool) or not isinstance(z, (int, float)) or not math.isfinite(z) or z < 0:
            raise ValueError(f"z must be a finite non-negative number, got {z!r}")
        z_val = float(z)
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    z2 = z_val * z_val
    denom = 1 + z2 / n
    center = (p + z2 / (2 * n)) / denom
    half = z_val * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n)) / denom
    # Clamp float noise at the boundaries (k == 0 or k == n give exactly 0 or 1 in theory).
    low = 0.0 if k == 0 else max(0.0, center - half)
    high = 1.0 if k == n else min(1.0, center + half)
    return (low, high)


def bootstrap_mean_ci(
    values: Sequence[float],
    *,
    n_boot: int = 10000,
    alpha: float = 0.05,
    rng: RngLike = None,
) -> Interval:
    """Percentile bootstrap CI for the mean of ``values``.

    Empty input gives an all-None interval; a single value gives the estimate with None bounds.
    """
    vals = _finite(values)
    alpha = _check_alpha(alpha)
    n_boot = _check_positive_int(n_boot, "n_boot")
    n = len(vals)
    if n == 0:
        return Interval(None, None, None)
    return _bootstrap(
        n,
        lambda idx: sum(map(vals.__getitem__, idx)) / n,
        fmean(vals),
        n_boot=n_boot,
        alpha=alpha,
        rng=rng,
    )


def paired_bootstrap_diff(
    a: Sequence[float],
    b: Sequence[float],
    *,
    n_boot: int = 10000,
    alpha: float = 0.05,
    rng: RngLike = None,
) -> Interval:
    """Percentile bootstrap CI for ``mean(b - a)``, resampling pairs (tasks) together."""
    if len(a) != len(b):
        raise ValueError("paired samples must have equal length")
    diffs = [y - x for x, y in zip(_finite(a), _finite(b), strict=True)]
    return bootstrap_mean_ci(diffs, n_boot=n_boot, alpha=alpha, rng=rng)


def paired_ratio_ci(
    a: Sequence[float],
    b: Sequence[float],
    *,
    n_boot: int = 10000,
    alpha: float = 0.05,
    rng: RngLike = None,
) -> Interval:
    """Percentile bootstrap CI for ``mean(b) / mean(a)``, resampling pairs together.

    A ratio of means (not a mean of per-task ratios) keeps cheap tasks from dominating and is
    defined even when some per-task baseline values are zero. If ``mean(a)`` is 0 the ratio is
    undefined and the estimate is None; resamples with a zero denominator are skipped.
    """
    return _paired_ratio_counted(a, b, n_boot=n_boot, alpha=alpha, rng=rng)[0]


def _paired_ratio_counted(
    a: Sequence[float],
    b: Sequence[float],
    *,
    n_boot: int,
    alpha: float,
    rng: RngLike,
) -> tuple[Interval, float]:
    """``paired_ratio_ci`` plus the fraction of resamples skipped for a zero denominator."""
    if len(a) != len(b):
        raise ValueError("paired samples must have equal length")
    xa = _finite(a)
    xb = _finite(b)
    alpha = _check_alpha(alpha)
    n_boot = _check_positive_int(n_boot, "n_boot")
    n = len(xa)
    if n == 0:
        return Interval(None, None, None), 0.0
    mean_a = fmean(xa)
    if mean_a == 0:
        return Interval(None, None, None), 0.0

    def ratio(idx: list[int]) -> float | None:
        den = sum(map(xa.__getitem__, idx))
        if den == 0:
            return None
        return sum(map(xb.__getitem__, idx)) / den

    return _bootstrap_counted(n, ratio, fmean(xb) / mean_a, n_boot=n_boot, alpha=alpha, rng=rng)


def sign_flip_test(
    diffs: Sequence[float],
    *,
    n_perm: int = 20000,
    rng: RngLike = None,
) -> float:
    """Two-sided paired sign-flip permutation test of mean(diffs) == 0.

    Under the null the two arms are exchangeable within a task, so each per-task difference is
    equally likely to have either sign. The statistic is ``|mean(diffs)|``; zero differences
    flip to themselves and stay in the denominator. Exact enumeration is used when at most 16
    differences are non-zero, otherwise Monte Carlo with the ``(hits + 1) / (n + 1)`` correction
    (which keeps the test valid). All-zero input gives 1.0; empty input gives NaN.
    """
    vals = _finite(diffs, "diffs")
    n_perm = _check_positive_int(n_perm, "n_perm")
    n = len(vals)
    if n == 0:
        return math.nan
    nonzero = [d for d in vals if d != 0]
    if not nonzero:
        return 1.0
    observed = abs(math.fsum(nonzero)) / n
    threshold = observed - _TIE_TOL

    if len(nonzero) <= _EXACT_MAX_NONZERO:
        sums = [0.0]
        for d in nonzero:
            sums = [s + d for s in sums] + [s - d for s in sums]
        hits = sum(1 for s in sums if abs(s) / n >= threshold)
        return hits / len(sums)

    r = _rng(rng)
    hits = 0
    for _ in range(n_perm):
        s = math.fsum(d if r.random() < 0.5 else -d for d in nonzero)
        if abs(s) / n >= threshold:
            hits += 1
    return (hits + 1) / (n_perm + 1)


def holm(pvalues: Sequence[float | None]) -> list[float | None]:
    """Holm step-down adjustment (controls the family-wise error rate).

    None (or NaN) entries are passed through as None and do not count toward the family size.
    Adjusted values are made monotone in the sorted order and capped at 1.
    """
    present: list[tuple[float, int]] = []
    for i, p in enumerate(pvalues):
        if p is None or (isinstance(p, float) and math.isnan(p)):
            continue
        if isinstance(p, bool) or not isinstance(p, (int, float)):
            raise ValueError(f"p-value must be a number in [0, 1], got {p!r}")
        fp = float(p)
        if math.isnan(fp):
            continue
        if not math.isfinite(fp) or not 0.0 <= fp <= 1.0:
            raise ValueError(f"p-value must be finite and in [0, 1], got {p!r}")
        present.append((fp, i))
    out: list[float | None] = [None] * len(pvalues)
    m = len(present)
    running = 0.0
    for rank, (p, i) in enumerate(sorted(present)):
        running = max(running, min(1.0, (m - rank) * p))
        out[i] = running
    return out


def paired_swap_test(
    a: Sequence[float],
    b: Sequence[float],
    statistic: Callable[[list[float], list[float]], float] | None = None,
    *,
    null: float = 0.0,
    n_perm: int = 20000,
    rng: RngLike = None,
) -> float:
    """Two-sided paired permutation test for any statistic of two paired samples.

    Under the null the arms are exchangeable within each pair, so each pair's two values are
    swapped with probability 1/2. ``statistic(a, b)`` defaults to ``mean(b) - mean(a)`` (then
    this equals :func:`sign_flip_test` on ``b - a``); for a ratio of means pass e.g.
    ``lambda a, b: math.log(fmean(b) / fmean(a))``. The p-value is the share of swap patterns
    whose ``|statistic - null|`` reaches the observed one: exact when at most 16 pairs differ,
    otherwise Monte Carlo with the ``(hits + 1) / (n + 1)`` correction. A statistic that raises
    ``ZeroDivisionError`` or returns NaN on a pattern counts that pattern as not reaching the
    observed value. Empty input gives NaN; no differing pair gives 1.0.
    """
    xa, xb = _finite(a, "a"), _finite(b, "b")
    if len(xa) != len(xb):
        raise ValueError("paired samples must have equal length")
    if isinstance(null, bool) or not isinstance(null, (int, float)) or not math.isfinite(null):
        raise ValueError(f"null must be a finite number, got {null!r}")
    n_perm = _check_positive_int(n_perm, "n_perm")
    if not xa:
        return math.nan
    if statistic is None:

        def statistic(u: list[float], v: list[float]) -> float:
            return (math.fsum(v) - math.fsum(u)) / len(u)

    observed = statistic(list(xa), list(xb))
    if not math.isfinite(observed):
        raise ValueError("the statistic is not finite on the observed data")
    threshold = abs(observed - null) - _TIE_TOL
    differ = [i for i in range(len(xa)) if xa[i] != xb[i]]
    if not differ:
        return 1.0

    def reaches(mask: int | list[bool]) -> bool:
        u, v = list(xa), list(xb)
        for j, i in enumerate(differ):
            if (mask >> j) & 1 if isinstance(mask, int) else mask[j]:
                u[i], v[i] = v[i], u[i]
        try:
            value = statistic(u, v)
        except ZeroDivisionError:
            return False
        return math.isfinite(value) and abs(value - null) >= threshold

    if len(differ) <= _EXACT_MAX_NONZERO:
        total = 1 << len(differ)
        return sum(reaches(m) for m in range(total)) / total
    r = _rng(rng)
    hits = sum(reaches([r.random() < 0.5 for _ in differ]) for _ in range(n_perm))
    return (hits + 1) / (n_perm + 1)


@dataclass(frozen=True)
class Paired:
    """Per-task means of two arms over the tasks both have (see :func:`pair_by_task`)."""

    tasks: list[str]  # sorted
    a: list[float]
    b: list[float]
    only_a: list[str]  # tasks with values in one arm only, sorted; left out of the pairs
    only_b: list[str]


def pair_by_task(a: Mapping[str, Sequence[float]], b: Mapping[str, Sequence[float]]) -> Paired:
    """Pair two arms by task: each task's value is the mean of its trials (e.g. 0/1 outcomes
    over repeats), so tasks, not trials, are the unit. Tasks with no values in an arm count as
    missing from it."""
    ma = {t: fmean(_finite(v)) for t, v in a.items() if len(v)}
    mb = {t: fmean(_finite(v)) for t, v in b.items() if len(v)}
    both = sorted(set(ma) & set(mb))
    return Paired(
        tasks=both,
        a=[ma[t] for t in both],
        b=[mb[t] for t in both],
        only_a=sorted(set(ma) - set(mb)),
        only_b=sorted(set(mb) - set(ma)),
    )


@dataclass(frozen=True)
class PairedSummary:
    n: int  # pairs
    mean_a: float | None
    mean_b: float | None
    diff: Interval  # mean(b - a) with a paired percentile bootstrap CI
    p_value: float  # two-sided sign-flip test of mean(b - a) == 0; NaN when n == 0
    better: int  # pairs with b > a
    worse: int
    tied: int


def paired_summary(
    a: Sequence[float],
    b: Sequence[float],
    *,
    alpha: float = 0.05,
    n_boot: int = 10000,
    n_perm: int = 20000,
    rng: RngLike = None,
) -> PairedSummary:
    """The standard paired comparison of ``b`` against ``a`` (e.g. the ``a`` and ``b`` of
    :func:`pair_by_task`): difference of means with a bootstrap CI, a sign-flip p-value and the
    counts of better, worse and tied pairs. The bootstrap and the test draw from separate
    streams derived from ``rng``, so each is reproducible on its own."""
    xa, xb = _finite(a, "a"), _finite(b, "b")
    if len(xa) != len(xb):
        raise ValueError("paired samples must have equal length")
    alpha = _check_alpha(alpha)
    n_boot = _check_positive_int(n_boot, "n_boot")
    n_perm = _check_positive_int(n_perm, "n_perm")
    base = _rng(rng).random() if isinstance(rng, random.Random) else (0 if rng is None else rng)
    diffs = [y - x for x, y in zip(xa, xb, strict=True)]
    return PairedSummary(
        n=len(xa),
        mean_a=fmean(xa) if xa else None,
        mean_b=fmean(xb) if xb else None,
        diff=paired_bootstrap_diff(xa, xb, n_boot=n_boot, alpha=alpha, rng=f"boot:{base}"),
        p_value=sign_flip_test(diffs, n_perm=n_perm, rng=f"perm:{base}"),
        better=sum(d > 0 for d in diffs),
        worse=sum(d < 0 for d in diffs),
        tied=sum(d == 0 for d in diffs),
    )


# --------------------------------------------------------------------------- analysis


def _finite_num(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        v = float(value)
    except OverflowError:
        return None
    return v if math.isfinite(v) else None


def _mean_or_none(values: Iterable[object]) -> float | None:
    vals = [v for raw in values if (v := _finite_num(raw)) is not None]
    return fmean(vals) if vals else None


def _cluster_mean_ci(
    groups: list[list[float]], *, n_boot: int, alpha: float, rng: RngLike
) -> Interval:
    """Per-trial mean with a CI that resamples whole tasks (clusters) of trials."""
    groups = [g for g in groups if g]
    if not groups:
        return Interval(None, None, None)
    sums = [math.fsum(g) for g in groups]
    counts = [len(g) for g in groups]
    estimate = math.fsum(sums) / sum(counts)
    return _bootstrap(
        len(groups),
        lambda idx: sum(map(sums.__getitem__, idx)) / sum(map(counts.__getitem__, idx)),
        estimate,
        n_boot=n_boot,
        alpha=alpha,
        rng=rng,
    )


def _final_attempts(records: Iterable[TrialRecord]) -> dict[str, TrialRecord]:
    final: dict[str, TrialRecord] = {}
    for rec in records:
        prev = final.get(rec.trial_id)
        if prev is None or rec.attempt >= prev.attempt:
            final[rec.trial_id] = rec
    return final


def _trial_groups(
    by_cell: dict[tuple[str, str], list[TrialRecord]],
    task_ids: list[str],
    arm: str,
    attr: str,
    sanitize: Callable[[object], float | None] = _finite_num,
) -> list[list[float]]:
    """Per task, the reported values of ``attr`` over the arm's completed trials."""
    return [
        [
            val
            for r in by_cell[(t, arm)]
            if r.status != "error" and (val := sanitize(getattr(r, attr))) is not None
        ]
        for t in task_ids
    ]


def _pairs(
    per_task: dict[str, dict[str, float]], base: str, arm: str, tasks: list[str]
) -> tuple[list[float], list[float]]:
    """(baseline, arm) per-task values, dropping tasks where either side is missing."""
    both = [t for t in tasks if t in per_task[base] and t in per_task[arm]]
    return [per_task[base][t] for t in both], [per_task[arm][t] for t in both]


def _arm_order(exp_meta: dict, finals: Iterable[TrialRecord]) -> list[str]:
    order: list[str] = []
    arms_cfg = (exp_meta.get("config") or {}).get("arms") or []
    for arm in arms_cfg:
        name = arm.get("name") if isinstance(arm, dict) else None
        if isinstance(name, str) and name not in order:
            order.append(name)
    for rec in finals:
        if rec.arm not in order:
            order.append(rec.arm)
    return order


def _short_list(items: Sequence[str], limit: int = 5) -> str:
    shown = ", ".join(items[:limit])
    return shown + (f" and {len(items) - limit} more" if len(items) > limit else "")


def _plural(n: int, word: str) -> str:
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def _model_matches(requested: str, used: str) -> bool:
    """Whether a used model ID plausibly is the requested one (aliases like "haiku" resolve)."""
    req, got = requested.lower(), used.lower()
    return req == got or req in got or got in req


def _environments(
    exp_meta: dict, finals: Sequence[TrialRecord], arms: Sequence[str]
) -> tuple[list[ArmEnvironment], list[str]]:
    """Models, CLI versions and start-up summaries per arm, with caveats.

    Empty when no final record carries any of them, so runs from before these fields
    existed produce exactly the report they always did.
    """
    requested: dict[str, str | None] = {}
    for cfg in (exp_meta.get("config") or {}).get("arms") or []:
        if isinstance(cfg, dict) and isinstance(cfg.get("name"), str):
            model = (cfg.get("agent") or {}).get("model")
            requested[cfg["name"]] = model if isinstance(model, str) else None

    envs: list[ArmEnvironment] = []
    leaky: dict[str, int] = {}  # arm -> trials whose agent loaded memory from outside
    breached: dict[str, int] = {}  # arm -> those of them excluded as isolation breaches
    for arm in arms:
        models: set[str] = set()
        versions: set[str] = set()
        sets: dict[str, set[str]] = {k: set() for k in ("tools", "mcp", "plugins", "skills")}
        init_trials = 0
        for rec in (r for r in finals if r.arm == arm):
            init = rec.agent_init if isinstance(rec.agent_init, dict) else None
            used = [m for m in rec.models or [] if isinstance(m, str)]
            if not used and init and isinstance(init.get("model"), str):
                used = [init["model"]]
            models.update(used)
            if isinstance(rec.agent_version, str):
                versions.add(rec.agent_version)
            if init is None:
                continue
            init_trials += 1
            if init.get("config_leaks"):
                leaky[arm] = leaky.get(arm, 0) + 1
                breached[arm] = breached.get(arm, 0) + bool(rec.isolation_breach)
            for key, field_name in (
                ("tools", "tools"),
                ("plugins", "plugins"),
                ("skills", "skills"),
            ):
                values = init.get(field_name)
                if isinstance(values, list):
                    sets[key].update(v for v in values if isinstance(v, str))
            for server in init.get("mcp_servers") or []:
                if isinstance(server, dict) and isinstance(server.get("name"), str):
                    sets["mcp"].add(server["name"])
        if models or versions or init_trials:
            envs.append(
                ArmEnvironment(
                    arm=arm,
                    requested_model=requested.get(arm),
                    models=sorted(models),
                    versions=sorted(versions),
                    init_trials=init_trials,
                    tools=sorted(sets["tools"]),
                    mcp_servers=sorted(sets["mcp"]),
                    plugins=sorted(sets["plugins"]),
                    skills=sorted(sets["skills"]),
                )
            )
    if not envs:
        return [], []

    notes: list[str] = [
        f"Arm {arm}: {n} trial(s) loaded memory or instruction files from outside the "
        "workspace (config_leaks in trials.jsonl), so they did not run with only the "
        "configuration under test."
        + (
            f" {breached[arm]} of them are excluded as isolation breaches until the run is resumed."
            if breached.get(arm)
            else ""
        )
        for arm, n in leaky.items()
    ]
    for e in envs:
        if len(e.models) > 1:
            notes.append(f"Arm {e.arm} used more than one model: {', '.join(e.models)}.")
        req = e.requested_model
        if req and e.models and not any(_model_matches(req, m) for m in e.models):
            notes.append(
                f"Arm {e.arm} requested model {req} but ran {', '.join(e.models)}; check that "
                "this is the model you meant to test."
            )
        if len(e.versions) > 1:
            notes.append(
                f"Arm {e.arm} ran under more than one agent version: {', '.join(e.versions)}."
            )
    with_versions = [e for e in envs if e.versions]
    if len({tuple(e.versions) for e in with_versions}) > 1:
        notes.append(
            "Arms ran under different agent versions ("
            + "; ".join(f"{e.arm}: {', '.join(e.versions)}" for e in with_versions)
            + "), which is a confound unless intended."
        )
    with_init = [e for e in envs if e.init_trials]
    if len(with_init) > 1:
        ref = with_init[0]
        for label, attr in (
            ("tools", "tools"),
            ("MCP servers", "mcp_servers"),
            ("plugins", "plugins"),
        ):
            diffs = []
            for e in with_init[1:]:
                extra = sorted(set(getattr(e, attr)) - set(getattr(ref, attr)))
                missing = sorted(set(getattr(ref, attr)) - set(getattr(e, attr)))
                if extra or missing:
                    parts = ([f"adds {_short_list(extra, 3)}"] if extra else []) + (
                        [f"lacks {_short_list(missing, 3)}"] if missing else []
                    )
                    diffs.append(f"{e.arm} {' and '.join(parts)}")
            if diffs:
                notes.append(
                    f"Arms differ in {label} (compared with {ref.arm}): {'; '.join(diffs)}. "
                    "That is a confound unless the difference is what you are testing."
                )
    return envs, notes


def _comparison_notes(arm: str, base: str, diffs: Sequence[float], alpha: float) -> list[str]:
    """Caveats on a pass-rate comparison that depend on the number and spread of paired tasks."""
    n = len(diffs)
    prefix = f"{arm} vs {base}:"
    if n < 2:
        return [f"{prefix} {n} paired task(s); at least 2 are needed to compare."]
    sentences: list[str] = []
    if max(diffs) - min(diffs) <= _TIE_TOL:
        sentences.append(
            f"every paired task has the same difference ({diffs[0] * 100:+.1f} pts). "
            "There is no variation across tasks, so the interval is not informative."
        )
    elif n < _FEW_TASKS:
        sentences.append(
            f"only {n} paired tasks. Intervals from few tasks tend to be too narrow; "
            "verdicts rely on the paired permutation test."
        )
    min_p = 2.0 ** (1 - n)  # every task differs, all in the same direction
    if min_p >= alpha:
        sentences.append(
            f"With {n} paired tasks no result can reach p < {alpha:g} "
            f"(the smallest possible p is {min_p:.4g})."
        )
    return [f"{prefix} " + " ".join(sentences)] if sentences else []


def _planned_only(exp_meta: dict, records: list[TrialRecord]) -> tuple[list[TrialRecord], int]:
    """Drop records outside the run's plan, so stray or stale lines can never enter the stats.

    The plan comes from the run's stored config; without one, every record is kept.
    """
    config = exp_meta.get("config") or {}
    task_ids = {t.get("id") for t in config.get("tasks") or [] if isinstance(t, dict)}
    arm_names = {a.get("name") for a in config.get("arms") or [] if isinstance(a, dict)}
    repeats = config.get("repeats")
    if not task_ids or not arm_names:
        return records, 0
    kept = [
        r
        for r in records
        if r.task in task_ids
        and r.arm in arm_names
        and (not isinstance(repeats, int) or isinstance(repeats, bool) or 0 <= r.repeat < repeats)
    ]
    return kept, len(records) - len(kept)


def _unverified_notes(arms: Sequence[str], finals: Sequence[TrialRecord]) -> list[str]:
    """A trial nobody could check for leaks must not read as a trial that was checked."""
    notes: list[str] = []
    for arm in arms:
        n = sum(
            r.arm == arm and r.status != "error" and r.leak_check == "unverified" for r in finals
        )
        if n:
            notes.append(
                f"Arm {arm}: {_plural(n, 'trial')} could not be checked for configuration loaded "
                "from outside the workspace (no init event listing memory paths), so they may "
                "not have run with only the configuration under test."
            )
    return notes


def _resume_notes(exp_meta: dict, finals: Sequence[TrialRecord]) -> list[str]:
    """Caveats on trials pooled across forced resumes, versions or grading modes."""
    notes: list[str] = []
    forced = exp_meta.get("forced_resumes")
    if isinstance(forced, list) and forced:
        changed = sorted({c for f in forced if isinstance(f, dict) for c in f.get("changed") or []})
        note = (
            f"This run was resumed {_plural(len(forced), 'time')} with --force past a change "
            f"({', '.join(changed)})."
        )
        current = exp_meta.get("fingerprint")
        earlier = sum(r.fingerprint is not None and r.fingerprint != current for r in finals)
        if earlier:
            note += (
                f" {earlier} of {len(finals)} recorded trials ran under an earlier experiment "
                "definition and are pooled here."
            )
        # Records from before the field existed: only a change of definition puts them in doubt.
        unknown = sum(r.fingerprint is None for r in finals)
        if unknown and "experiment definition" in changed:
            note += (
                f" {unknown} of {len(finals)} recorded trials do not say which definition they "
                "ran under and are pooled here."
            )
        notes.append(note)
    for label, attr in (("agent-ab versions", "tool_version"), ("grading modes", "grading")):
        seen = {getattr(r, attr) for r in finals if r.status != "error"}
        if len(seen) > 1:
            shown = ", ".join(sorted(str(v) if v else "not recorded" for v in seen))
            notes.append(f"Trials were graded under more than one of {label}: {shown}.")
    return notes


def analyze(
    exp_meta: dict,
    records: Iterable[TrialRecord],
    *,
    baseline: str | None = None,
    alpha: float = 0.05,
    seed: int = 0,
    n_boot: int = 10000,
) -> Analysis:
    """Summarise a run: per-arm estimates, paired comparisons against the baseline, caveats.

    Only the final attempt of each trial counts. Trials whose final attempt is an
    infrastructure error are excluded from rates and costs but counted in ``errors``.
    Deterministic for a given ``seed``.
    """
    alpha = _check_alpha(alpha)
    n_boot = _check_positive_int(n_boot, "n_boot")
    records = list(records)
    all_records, foreign = _planned_only(exp_meta, records)
    kept_ids = {id(r) for r in all_records}
    foreign_cost = math.fsum(_cost(r) for r in records if id(r) not in kept_ids)
    finals = sorted(_final_attempts(all_records).values(), key=lambda r: r.trial_id)
    arms = _arm_order(exp_meta, finals)
    base = (
        baseline
        if baseline is not None
        else exp_meta.get("baseline") or (arms[0] if arms else None)
    )
    if base is None or base not in arms:
        raise ValueError(f"unknown baseline arm {base!r}; arms: {', '.join(arms) or '(none)'}")

    # Each statistic gets its own named stream so results do not depend on arm order.
    def rng_for(purpose: str) -> random.Random:
        return random.Random(f"agent-ab:{seed}:{purpose}")

    # (task, arm) -> final records
    by_cell: dict[tuple[str, str], list[TrialRecord]] = {}
    for rec in finals:
        by_cell.setdefault((rec.task, rec.arm), []).append(rec)
    tasks = sorted({t for t, _ in by_cell})

    cells: list[TaskCell] = []
    frac: dict[str, dict[str, float]] = {a: {} for a in arms}  # arm -> task -> pass fraction
    task_cost: dict[str, dict[str, float]] = {a: {} for a in arms}
    task_dur: dict[str, dict[str, float]] = {a: {} for a in arms}
    for task in tasks:
        for arm in arms:
            recs = by_cell.get((task, arm))
            if not recs:
                continue
            done = [r for r in recs if r.status != "error"]
            passes = sum(1 for r in done if r.status == "pass")
            cost = _mean_or_none(sane_cost(r.cost_usd) for r in done)
            dur = _mean_or_none(r.duration_s for r in done)
            cells.append(TaskCell(task, arm, len(done), passes, len(recs) - len(done), cost, dur))
            if done:
                frac[arm][task] = passes / len(done)
                if cost is not None:
                    task_cost[arm][task] = cost
                if dur is not None:
                    task_dur[arm][task] = dur

    notes: list[str] = []
    if foreign:
        notes.append(
            f"{foreign} recorded attempt(s) do not belong to this run's tasks, arms or repeats "
            "and were ignored."
            + (f" Their spend of ${foreign_cost:.2f} is not in the totals." if foreign_cost else "")
        )
    summaries: list[ArmSummary] = []
    z_wilson = _z_for_alpha(alpha)
    for arm in arms:
        recs = [r for r in finals if r.arm == arm]
        done = [r for r in recs if r.status != "error"]
        passes = sum(1 for r in done if r.status == "pass")
        n = len(done)
        task_ids = sorted(frac[arm])
        pass_rate = bootstrap_mean_ci(
            [frac[arm][t] for t in task_ids],
            n_boot=n_boot,
            alpha=alpha,
            rng=rng_for(f"pass_rate:{arm}"),
        )
        if n:
            lo, hi = wilson_interval(passes, n, z=z_wilson)
            wilson = Interval(passes / n, lo, hi)
        else:
            wilson = Interval(None, None, None)

        costs = [c for r in done if (c := sane_cost(r.cost_usd)) is not None]
        total_cost = math.fsum(costs) if costs else None
        summaries.append(
            ArmSummary(
                arm=arm,
                trials=n,
                errors=len(recs) - n,
                passes=passes,
                tasks=len(task_ids),
                pass_rate=pass_rate,
                pass_rate_wilson=wilson,
                mean_cost_usd=_cluster_mean_ci(
                    _trial_groups(by_cell, task_ids, arm, "cost_usd", sane_cost),
                    n_boot=n_boot,
                    alpha=alpha,
                    rng=rng_for(f"cost:{arm}"),
                ),
                total_cost_usd=total_cost,
                mean_duration_s=_cluster_mean_ci(
                    _trial_groups(by_cell, task_ids, arm, "duration_s"),
                    n_boot=n_boot,
                    alpha=alpha,
                    rng=rng_for(f"duration:{arm}"),
                ),
                mean_input_tokens=_mean_or_none(r.input_tokens for r in done),
                mean_output_tokens=_mean_or_none(r.output_tokens for r in done),
                mean_turns=_mean_or_none(r.turns for r in done),
                cost_per_pass_usd=(total_cost / passes)
                if total_cost is not None and passes
                else None,
            )
        )
        if n and not costs:
            notes.append(f"Cost was not reported for arm {arm}; cost figures are unavailable.")
        elif costs and len(costs) < n:
            notes.append(
                f"Cost was reported for only {len(costs)} of {n} completed trials in arm {arm}; "
                "its cost totals are partial."
            )
        if len(task_ids) == 1:
            notes.append(
                f"Arm {arm} completed only one task, so its pass-rate interval is not computed."
            )

    # Paired comparisons against the baseline, over tasks completed in both arms.
    comparisons: list[Comparison] = []
    for arm in arms:
        if arm == base:
            continue
        paired = sorted(set(frac[arm]) & set(frac[base]))
        diffs = [frac[arm][t] - frac[base][t] for t in paired]
        diff_ci = paired_bootstrap_diff(
            [frac[base][t] for t in paired],
            [frac[arm][t] for t in paired],
            n_boot=n_boot,
            alpha=alpha,
            rng=rng_for(f"diff:{arm}"),
        )
        p = sign_flip_test(diffs, rng=rng_for(f"perm:{arm}")) if paired else None
        cost_ratio, cost_skipped = _paired_ratio_counted(
            *_pairs(task_cost, base, arm, paired),
            n_boot=n_boot,
            alpha=alpha,
            rng=rng_for(f"cost_ratio:{arm}"),
        )
        dur_ratio, dur_skipped = _paired_ratio_counted(
            *_pairs(task_dur, base, arm, paired),
            n_boot=n_boot,
            alpha=alpha,
            rng=rng_for(f"duration_ratio:{arm}"),
        )

        comparisons.append(
            Comparison(
                arm=arm,
                baseline=base,
                paired_tasks=len(paired),
                pass_rate_diff=diff_ci,
                p_value=p,
                p_value_adjusted=None,
                cost_ratio=cost_ratio,
                duration_ratio=dur_ratio,
                tasks_better=sum(1 for d in diffs if d > _TIE_TOL),
                tasks_worse=sum(1 for d in diffs if d < -_TIE_TOL),
                tasks_tied=sum(1 for d in diffs if abs(d) <= _TIE_TOL),
                verdict="insufficient data",
            )
        )
        notes.extend(_comparison_notes(arm, base, diffs, alpha))
        for skipped, what in ((cost_skipped, "cost"), (dur_skipped, "time")):
            if skipped > _MAX_SKIPPED_FRACTION:
                notes.append(
                    f"{arm} vs {base}: the {what} ratio interval is unreliable because the "
                    f"baseline {what} is mostly zero ({skipped:.0%} of bootstrap resamples had "
                    "a zero baseline and were skipped)."
                )

    for comp, adj in zip(comparisons, holm([c.p_value for c in comparisons]), strict=True):
        comp.p_value_adjusted = adj
        ci = comp.pass_rate_diff
        if comp.paired_tasks < 2:
            comp.verdict = "insufficient data"
        elif adj is not None and adj < alpha and ci.low is not None and ci.low > 0:
            comp.verdict = "better"
        elif adj is not None and adj < alpha and ci.high is not None and ci.high < 0:
            comp.verdict = "worse"
        else:
            # Includes a significant p with a CI touching 0: the two methods disagree at the
            # margin, and the conservative reading is that no difference was detected.
            comp.verdict = "no detectable difference"

    flaky = sorted({c.task for c in cells if 0 < c.passes < c.trials})

    completed = sum(1 for r in finals if r.status != "error")
    errors = len(finals) - completed
    planned = int(exp_meta.get("planned_trials") or 0)
    spent = [c for r in all_records if (c := sane_cost(r.cost_usd)) is not None]
    bad_costs = sum(
        1 for r in all_records if r.cost_usd is not None and sane_cost(r.cost_usd) is None
    )
    if bad_costs:
        notes.append(
            f"{_plural(bad_costs, 'recorded attempt')} had invalid or out-of-range cost values "
            "and were treated as unknown."
        )

    max_retries = stored_max_retries(exp_meta)
    breaches = breach_counts(all_records)
    still_open = sum(not is_done(r, max_retries, breaches[r.trial_id]) for r in finals)
    if still_open:
        notes.insert(
            0,
            f"{_plural(still_open, 'trial')} excluded for now: the last attempt was an "
            "infrastructure error or isolation breach, and resuming the run tries again.",
        )
    if errors > still_open:
        notes.insert(
            0,
            f"{_plural(errors - still_open, 'trial')} excluded as infrastructure errors "
            "(final attempt failed for reasons outside the configuration under test).",
        )
    shares = {s.arm: (s.errors, s.errors + s.trials) for s in summaries if s.errors + s.trials}
    if len({e / n for e, n in shares.values()}) > 1:
        shown = ", ".join(f"{arm} {e} of {n}" for arm, (e, n) in shares.items())
        notes.append(
            f"Arms lost different shares of their trials to exclusion ({shown}). If an arm's "
            "failures were misread as infrastructure, its pass rate is too high: read the "
            "excluded attempts before trusting the comparison."
        )
    finished = len(finals) - still_open
    if planned and finished < planned:
        notes.append(
            f"The run is incomplete: {finished} of {planned} planned trials finished "
            "(stopped early, for example by the budget or an interruption)."
        )
    one_sided = sorted(t for t in tasks if 0 < sum(1 for a in arms if t in frac[a]) < len(arms))
    if one_sided:
        notes.append(
            f"{_plural(len(one_sided), 'task')} completed in only some arms "
            f"({_short_list(one_sided)}); excluded from comparisons that lack them."
        )
    trial_counts = {c.trials for c in cells if c.trials}
    if len(trial_counts) > 1:
        notes.append(
            f"Completed trials per task and arm range from {min(trial_counts)} to "
            f"{max(trial_counts)}; pass fractions based on fewer trials are noisier."
        )

    environment, environment_notes = _environments(exp_meta, finals, arms)
    notes.extend(environment_notes)
    notes.extend(_unverified_notes(arms, finals))
    notes.extend(_resume_notes(exp_meta, finals))

    return Analysis(
        experiment=str(exp_meta.get("experiment", "")),
        baseline=base,
        alpha=alpha,
        arms=summaries,
        comparisons=comparisons,
        cells=cells,
        flaky_tasks=flaky,
        planned_trials=planned,
        completed_trials=completed,
        error_trials=errors,
        total_cost_usd=math.fsum(spent) if spent else None,
        notes=notes,
        environment=environment,
    )
