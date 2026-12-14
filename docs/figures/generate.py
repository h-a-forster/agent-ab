"""Generate the publication figures in ``docs/figures/`` from committed run data.

Every number is read directly from ``docs/results/*/analysis.json`` or simulated with
``agent_ab.power`` (seed 0, default options), so the plots stay in sync with the reports.

Run without adding runtime dependencies to agent-ab::

    uv run --no-build --with matplotlib python docs/figures/generate.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker

ROOT = Path(__file__).resolve().parents[2]
RESULTS_DIR = ROOT / "docs" / "results"
OUT_DIR = Path(__file__).resolve().parent

# Allow running directly from a source checkout without installing in editable mode.
sys.path.insert(0, str(ROOT / "src"))

from agent_ab import power  # noqa: E402


def _setup_style() -> None:
    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["DejaVu Sans", "Arial", "Helvetica"],
            "font.size": 9.5,
            "axes.titlesize": 10.5,
            "axes.titleweight": "bold",
            "axes.labelsize": 9.3,
            "axes.edgecolor": "#c8cdd4",
            "axes.linewidth": 0.9,
            "xtick.color": "#3c434d",
            "ytick.color": "#1c2026",
            "text.color": "#1c2026",
            "figure.facecolor": "#ffffff",
            "axes.facecolor": "#ffffff",
            "savefig.facecolor": "#ffffff",
            "savefig.dpi": 300,
        }
    )


def _load_comparison(run_name: str) -> dict:
    doc = json.loads((RESULTS_DIR / run_name / "analysis.json").read_text(encoding="utf-8"))
    analysis = doc["analysis"]
    return {
        "analysis": analysis,
        "comp": analysis["comparisons"][0],
    }


def make_experiments_summary() -> Path:
    """Three-panel paired forest plot of the published Claude Code experiments."""
    rows = [
        (
            "haiku-5-5-no-tests",
            "No-tests vs control\nHaiku 5.5 · 50 tasks × 3\n(published)",
            "#1b5e99",
            "o",
            True,
        ),
        (
            "haiku-5-5-no-tests-rerun",
            "No-tests vs control*\nHaiku 5.5 · 50 tasks × 3\n(re-run, current grader)",
            "#b86b00",
            "o",
            False,
        ),
        (
            "haiku",
            "No-tests vs control\nHaiku 4.5 · 10 tasks × 3\n(underpowered pilot)",
            "#5f6c7b",
            "s",
            True,
        ),
        (
            "haiku-vs-sonnet-5-5",
            "Sonnet 5.5 vs Haiku 5.5\nModel comparison\n50 tasks × 1",
            "#82366d",
            "D",
            True,
        ),
    ]
    data = [
        (_load_comparison(name), label, color, marker, filled)
        for name, label, color, marker, filled in rows
    ]

    fig, axes = plt.subplots(
        1,
        3,
        figsize=(12.2, 5.2),
        sharey=True,
        gridspec_kw={"width_ratios": [1.16, 1.12, 1.0], "wspace": 0.14},
    )
    ys = list(range(len(data) - 1, -1, -1))
    row_bg = ["#ffffff", "#f6f7f9", "#ffffff", "#f6f7f9"]

    for ax in axes:
        for idx, y in enumerate(ys):
            if idx % 2 == 1:
                ax.axhspan(y - 0.45, y + 0.45, color="#f6f7f9", zorder=0)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color("#d5d9e0")
        ax.tick_params(axis="y", length=0)
        ax.grid(axis="x", color="#e6e9ee", linewidth=0.8, zorder=1)
        ax.set_axisbelow(True)

    # Panel A: Pass-rate difference (pts)
    ax = axes[0]
    ax.axvline(0.0, color="#6d7682", linestyle="--", linewidth=1.1, zorder=2)
    ax.set_xlim(-34, 30)
    ax.set_xticks([-30, -20, -10, 0, 10, 20])
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{x:+.0f}" if x else "0"))
    ax.set_title("Pass-rate difference (pts)", pad=10)
    ax.set_xlabel("arm − baseline  (← lower | higher →)", labelpad=6)

    for idx, (y, (entry, _label, color, marker, filled)) in enumerate(zip(ys, data, strict=True)):
        iv = entry["comp"]["pass_rate_diff"]
        est, lo, hi = iv["estimate"] * 100, iv["low"] * 100, iv["high"] * 100
        ax.hlines(y, lo, hi, color=color, linewidth=2.2, zorder=3)
        ax.vlines([lo, hi], y - 0.08, y + 0.08, color=color, linewidth=1.6, zorder=3)
        ax.plot(
            est,
            y,
            marker=marker,
            markersize=7.2,
            color=color,
            markerfacecolor=color if filled else "#ffffff",
            markeredgewidth=1.8,
            zorder=4,
        )
        est_s = "0.0" if abs(est) < 0.05 else f"{est:+.1f}"
        lo_s = "0.0" if abs(lo) < 0.05 else f"{lo:+.1f}"
        hi_s = "0.0" if abs(hi) < 0.05 else f"{hi:+.1f}"
        ax.text(
            est,
            y + 0.17,
            f"{est_s} [{lo_s}, {hi_s}]",
            fontsize=8.3,
            color="#22272e",
            ha="center",
            va="bottom",
            bbox={"fc": row_bg[idx], "ec": "none", "pad": 1.0, "alpha": 0.9},
            zorder=5,
        )

    # Panel B: Cost per trial ratio (log scale)
    ax = axes[1]
    ax.set_xscale("log")
    ax.axvline(1.0, color="#6d7682", linestyle="--", linewidth=1.1, zorder=2)
    ax.set_xlim(0.32, 7.2)
    ax.set_xticks([0.5, 1.0, 2.0, 4.0])
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"×{x:g}"))
    ax.xaxis.set_minor_locator(mticker.NullLocator())
    ax.set_title("Cost per trial ratio (log)", pad=10)
    ax.set_xlabel("arm / baseline  (← cheaper | costlier →)", labelpad=6)

    for idx, (y, (entry, _label, color, marker, filled)) in enumerate(zip(ys, data, strict=True)):
        iv = entry["comp"]["cost_ratio"]
        est, lo, hi = iv["estimate"], iv["low"], iv["high"]
        ax.hlines(y, lo, hi, color=color, linewidth=2.2, zorder=3)
        ax.vlines([lo, hi], y - 0.08, y + 0.08, color=color, linewidth=1.6, zorder=3)
        ax.plot(
            est,
            y,
            marker=marker,
            markersize=7.2,
            color=color,
            markerfacecolor=color if filled else "#ffffff",
            markeredgewidth=1.8,
            zorder=4,
        )
        lx = min(est, 3.2) if est > 2.8 else max(est, 0.62)
        ax.text(
            lx,
            y + 0.17,
            f"×{est:.2f} [{lo:.2f}, {hi:.2f}]",
            fontsize=8.3,
            color="#22272e",
            ha="center",
            va="bottom",
            bbox={"fc": row_bg[idx], "ec": "none", "pad": 1.0, "alpha": 0.9},
            zorder=5,
        )

    # Panel C: Time per trial ratio (log scale)
    ax = axes[2]
    ax.set_xscale("log")
    ax.axvline(1.0, color="#6d7682", linestyle="--", linewidth=1.1, zorder=2)
    ax.set_xlim(0.32, 1.32)
    ax.set_xticks([0.4, 0.6, 0.8, 1.0, 1.2])
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"×{x:g}"))
    ax.xaxis.set_minor_locator(mticker.NullLocator())
    ax.set_title("Time per trial ratio (log)", pad=10)
    ax.set_xlabel("arm / baseline  (← faster | slower →)", labelpad=6)

    for idx, (y, (entry, _label, color, marker, filled)) in enumerate(zip(ys, data, strict=True)):
        iv = entry["comp"]["duration_ratio"]
        est, lo, hi = iv["estimate"], iv["low"], iv["high"]
        ax.hlines(y, lo, hi, color=color, linewidth=2.2, zorder=3)
        ax.vlines([lo, hi], y - 0.08, y + 0.08, color=color, linewidth=1.6, zorder=3)
        ax.plot(
            est,
            y,
            marker=marker,
            markersize=7.2,
            color=color,
            markerfacecolor=color if filled else "#ffffff",
            markeredgewidth=1.8,
            zorder=4,
        )
        lx = max(est, 0.56)
        ax.text(
            lx,
            y + 0.17,
            f"×{est:.2f} [{lo:.2f}, {hi:.2f}]",
            fontsize=8.3,
            color="#22272e",
            ha="center",
            va="bottom",
            bbox={"fc": row_bg[idx], "ec": "none", "pad": 1.0, "alpha": 0.9},
            zorder=5,
        )

    axes[0].set_yticks(ys)
    axes[0].set_yticklabels([row[1] for row in data], fontsize=8.8)
    axes[0].set_ylim(-0.55, len(data) - 0.35)

    fig.suptitle(
        "Claude Code A/B Experiments: Task-Paired Effects (95% Task-Bootstrap CIs)",
        fontsize=12.5,
        fontweight="bold",
        y=0.965,
        x=0.55,
    )
    fig.text(
        0.55,
        0.90,
        "Every pass-rate interval crosses zero (no detectable difference); "
        "Haiku 5.5 baselines are 94–97%, so ceiling effects limit pass-rate sensitivity.",
        ha="center",
        fontsize=9.0,
        color="#4d5562",
    )
    fig.text(
        0.02,
        0.02,
        "* Re-run (hollow marker) loaded the machine owner's user-level CLAUDE.md in both arms "
        "(asking for a failing test per fix), confounding cost and time comparisons with the "
        "published run.\nSource: docs/results/{haiku-5-5-no-tests, haiku-5-5-no-tests-rerun, "
        "haiku, haiku-vs-sonnet-5-5}/analysis.json.",
        fontsize=7.8,
        color="#5d646e",
        va="bottom",
    )

    fig.subplots_adjust(left=0.21, right=0.98, top=0.80, bottom=0.20)
    out = OUT_DIR / "experiments_summary.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


def make_power_curves() -> Path:
    """Two-panel power curves computed directly with ``agent_ab.power.run_plan``."""
    opts = power.parse_options(
        effect="10,20",
        tasks="10,15,20,25,30,40,50,75,100,150,200",
        repeats="1,3",
        alpha="0.05",
        sims="400",
        seed="0",
    )
    plan = power.run_plan(power.beta_model(), opts)

    fig, axes = plt.subplots(1, 2, figsize=(11.4, 4.8), sharey=True, gridspec_kw={"wspace": 0.12})

    styles = {
        3: {"color": "#1b5e99", "linestyle": "-", "marker": "o", "label": "3 repeats / task"},
        1: {"color": "#64748b", "linestyle": "--", "marker": "s", "label": "1 repeat / task"},
    }

    for ax, effect in zip(axes, (20.0, 10.0), strict=True):
        ax.axhline(80.0, color="#b23a30", linestyle=":", linewidth=1.2, zorder=2)
        ax.text(198, 82.0, "80% target", fontsize=8.3, color="#b23a30", ha="right", va="bottom")

        for rep in (3, 1):
            pts = [r for r in plan.rows if r.effect == effect and r.repeats == rep]
            xs = [r.tasks for r in pts]
            ys = [r.power * 100 for r in pts]
            ses = [r.se * 100 for r in pts]
            st = styles[rep]
            ax.fill_between(
                xs,
                [max(0.0, y - se) for y, se in zip(ys, ses, strict=True)],
                [min(100.0, y + se) for y, se in zip(ys, ses, strict=True)],
                color=st["color"],
                alpha=0.14,
                zorder=2,
            )
            ax.plot(
                xs,
                ys,
                color=st["color"],
                linestyle=st["linestyle"],
                marker=st["marker"],
                markersize=5.2,
                linewidth=2.0,
                label=st["label"],
                zorder=3,
            )

        rec = plan.recommendation(effect)
        if rec is not None:
            rx, ry = rec.tasks, rec.power * 100
            ring_color = styles[rec.repeats]["color"]
            ax.scatter(
                [rx],
                [ry],
                s=100,
                facecolors="none",
                edgecolors=ring_color,
                linewidths=1.9,
                zorder=5,
            )
            if effect == 20.0:
                row25 = next(
                    r for r in plan.rows if r.effect == 20.0 and r.tasks == 25 and r.repeats == 3
                )
                xytext = (102, 46)
                box_fc, box_ec, txt_c = "#f8fafc", "#94a3b8", "#334155"
                label = (
                    f"Smallest ≥80%:\n"
                    f"{rec.tasks} tasks × {rec.repeats} rep ({rec.trials} trials → {ry:.0f}%)\n"
                    f"25 × 3 ties at {row25.trials} trials ({row25.power * 100:.0f}%)"
                )
            else:
                xytext = (10, 83)
                box_fc, box_ec, txt_c = "#eef4fb", "#9ab7d9", "#143d66"
                label = (
                    f"Smallest ≥80%:\n"
                    f"{rec.tasks} tasks × {rec.repeats} rep\n"
                    f"({rec.trials} trials → {ry:.0f}%)"
                )
            ax.annotate(
                label,
                xy=(rx, ry),
                xytext=xytext,
                fontsize=8.1,
                color=txt_c,
                bbox={"boxstyle": "round,pad=0.35", "fc": box_fc, "ec": box_ec, "lw": 0.9},
                arrowprops={"arrowstyle": "->", "color": ring_color, "lw": 1.15},
                zorder=6,
            )

        if effect == 20.0:
            row10 = next(
                r for r in plan.rows if r.effect == 20.0 and r.tasks == 10 and r.repeats == 3
            )
            ax.annotate(
                f"10 × 3 pilot: {row10.power * 100:.0f}% power",
                xy=(10, row10.power * 100),
                xytext=(54, 8),
                fontsize=8.1,
                color="#475569",
                bbox={"boxstyle": "round,pad=0.3", "fc": "#f8fafc", "ec": "#cbd5e1", "lw": 0.8},
                arrowprops={"arrowstyle": "->", "color": "#64748b", "lw": 1.0},
                zorder=6,
            )

        ax.set_title(f"True pass-rate effect: +{effect:.0f} pts", pad=10)
        ax.set_xlabel("Number of tasks in suite")
        ax.set_xlim(4, 208)
        ax.set_xticks([10, 25, 50, 75, 100, 150, 200])
        ax.set_ylim(-3, 106)
        ax.set_yticks([0, 20, 40, 60, 80, 100])
        ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda y, _: f"{y:.0f}%"))
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.grid(True, color="#e6e9ee", linewidth=0.8, zorder=1)
        ax.set_axisbelow(True)

    axes[0].set_ylabel("Statistical power (detection rate)")
    axes[1].legend(loc="lower right", frameon=True, facecolor="#ffffff", edgecolor="#d5d9e0")

    fp = plan.false_positive
    fp_note = (
        f"False-positive check at effect 0 ({fp.tasks} tasks × {fp.repeats} repeats): "
        f"{fp.power * 100:.1f}% (nominal ≤ 5%)."
        if fp is not None
        else ""
    )
    fig.suptitle(
        "How Many Tasks Do You Need? Statistical Power by Suite Size and Repeats",
        fontsize=12.5,
        fontweight="bold",
        y=0.965,
    )
    fig.text(
        0.5,
        0.898,
        "Simulated with agent-ab power (paired sign-flip p < 0.05 & 95% task-bootstrap CI "
        "excluding 0; Beta(0.7, 0.7) task difficulty; 400 sims, seed 0).",
        ha="center",
        fontsize=8.9,
        color="#4d5562",
    )
    fig.text(
        0.02,
        0.02,
        f"Shaded bands show ±1 Monte Carlo SE. Homogeneous logit-shift model; heterogeneous "
        f"per-task effects lower power, so read curves as optimistic to realistic.\n{fp_note}",
        fontsize=7.9,
        color="#5d646e",
        va="bottom",
    )

    fig.subplots_adjust(left=0.075, right=0.98, top=0.79, bottom=0.20)
    out = OUT_DIR / "power_curves.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


def main() -> None:
    _setup_style()
    p1 = make_experiments_summary()
    print(f"wrote {p1.relative_to(ROOT).as_posix()}")
    p2 = make_power_curves()
    print(f"wrote {p2.relative_to(ROOT).as_posix()}")


if __name__ == "__main__":
    main()
