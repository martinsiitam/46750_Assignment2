"""Question 3 figures (python main.py --q3_compare --n_scenarios <n> --visuals), drawn from the tables of
src/q3_compare.py, so a figure never shows a number that the CSV files do not hold.

    n_study                expected cost and the budget outside its band against the number of training scenarios,
                           with the cost under own choice in a panel of its own
    sensitivity_N<n>       expected cost against the risk each variant hedges, on the training scenarios and on the
                           unseen ones, coordinated; and the cost against CVaR95 under own choice
    cost_distribution_N<n> the total cost per unseen scenario of every policy, under both tie-breaks

The SDP models are one model with settings, so they share one colour (teal); the variants differ by marker shape
(SDP a circle, SDP^CC a square, SDP^CVaR a triangle), and their settings are written next to them. DP^det keeps its
colour from the earlier figures. Own choice gets panels of its own: its costs lie about 100 DKK above the coordinated
ones, which on a shared axis would flatten the few DKK between the policies. The titles say what is shown; the
findings belong in the report's captions.
"""
from __future__ import annotations

import math
from fractions import Fraction

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.colors import to_rgba
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle

from src.plotting import (EXCEED_COLOR, INK, INK_2, INK_3, MODEL_COLORS, MODEL_NAMES, REFERENCE_GREY, _new_figure,
                          _style, _table)
from src.q3_compare import IN_SAMPLE, OUT_OF_SAMPLE, TRAINING
from src.q3_replay import COORDINATED, OWN_CHOICE

SDP_COLOR = "#0090a8"   # teal, validated next to DP^det's plum and the red of "no solution"
MARKERS = {"DP^det": "D", "SDP": "o", "SDP^CC": "s", "SDP^CVaR": "^"}
FAMILY_NAMES = {"SDP": "Stochastic dynamic pricing",
                "SDP^CC": "Stochastic dynamic pricing, few budget violations",
                "SDP^CVaR": "Stochastic dynamic pricing, risk-averse"}
NO_SOLUTION_CELL = "no solution in 600 s"


def _color(model: str) -> str:
    return MODEL_COLORS["DP^det"] if model == "DP^det" else SDP_COLOR


def _setting(row) -> str:
    """The settings of an SDP model in words, e.g. "ε = 1/3" or "λ = 1/2, exact balance"; "" for none."""
    parts = []
    if pd.notna(row.get("epsilon")):
        parts.append(f"ε = {row['epsilon']}")
    if pd.notna(row.get("cvar_weight")):
        parts.append(f"λ = {row['cvar_weight']}")
    if row.get("model") != "DP^det" and str(row.get("budget_slack_dkk")) == "0":
        parts.append("exact balance")
    return ", ".join(parts)


def policy_name(row, lines: int = 1) -> str:
    """The plain name of a policy, with its settings; on two lines when lines = 2."""
    if row["model"] == "DP^det":
        name = MODEL_NAMES["DP^det"]
        return name.replace(", expected", ",\nexpected") if lines == 2 else name
    setting = _setting(row)
    family = FAMILY_NAMES[row["model"]]
    if lines == 2:
        first, _, rest = family.partition(", ")
        second = ", ".join(part for part in (rest, setting) if part)
        return first + ("\n" + second if second else "")
    return family + (", " + setting if setting else "")


def _recolor_cells(ax, colors: list[str]) -> None:
    """Colour the first cell of every table row (the policy) in its model's colour (_table knows MODEL_COLORS only),
    and every "no solution" cell in red."""
    for (row, col), cell in ax.tables[0].get_celld().items():
        if row > 0 and col == 0:
            cell.set_text_props(color=colors[row - 1], weight="bold")
        elif row > 0 and cell.get_text().get_text().startswith(NO_SOLUTION_CELL):
            cell.set_text_props(color=EXCEED_COLOR)


def _solver_cell(status, mip_gap, solve_time_s=None, note=None) -> str:
    """How the solve ended: optimal (with its time), stopped at the time limit (with its gap) or no solution."""
    star = "*" if isinstance(note, str) else ""
    if status == "optimal":
        return "optimal" + ("" if solve_time_s is None else f", {float(solve_time_s):.1f} s") + star
    if status == "time limit":
        return f"gap {float(mip_gap):.2%} at 600 s{star}"
    return NO_SOLUTION_CELL if isinstance(status, str) else "-"


def _table_and_panels(width: float, table_rows: int, panel_height: float, n_panels: int = 2, sharey: bool = False):
    """A table across the top and n_panels panels side by side under it (_new_figure stacks its panels)."""
    _style()
    table_height = 0.28 * (table_rows + 2)   # as in _new_figure: the header takes two lines
    fig = plt.figure(figsize=(width, table_height + panel_height + 0.9), layout="constrained")
    grid = fig.add_gridspec(2, n_panels, height_ratios=[table_height, panel_height])
    panels = [fig.add_subplot(grid[1, 0])]
    for col in range(1, n_panels):
        panels.append(fig.add_subplot(grid[1, col], sharey=panels[0] if sharey else None))
    return fig, fig.add_subplot(grid[0, :]), panels


def _stage(table: pd.DataFrame, key: str, stage: str, tie_break: str | None = None):
    rows = table[(table["policy_key"] == key) & (table["stage"] == stage)]
    if tie_break is not None:
        rows = rows[rows["tie_break"] == tie_break]
    return None if rows.empty else rows.iloc[0]


# ---------------------------------------------------------------------------------------------------- N study
def plot_n_study(n_study: pd.DataFrame) -> plt.Figure:
    """Base SDP within ±2 DKK against the number of training scenarios N: expected cost, the share of scenarios with a
    deficit, and with a surplus above the slack, on the training scenarios (solid) and on the unseen ones (dashed,
    coordinated). DP^det on the same draws (its in-sample replay, solid) and on the unseen ones (dashed) is the
    reference. The unseen cost under own choice (dotted) has a panel of its own; its share in deficit is in the table.
    N = 1 (theta = 1) is the validation, apart from the study. The exact-balance runs are in the table."""
    relaxed = n_study[n_study["policy_key"] == "SDP_slack2"].sort_values("n_scenarios")
    exact = n_study[n_study["policy_key"] == "SDP"].sort_values("n_scenarios")
    det = n_study[n_study["policy_key"] == "DP_det"].iloc[0]
    sizes = sorted(set(relaxed["n_scenarios"].astype(int)) | set(exact["n_scenarios"].astype(int)))

    def cells(rows: pd.DataFrame, cell) -> list[str]:
        by_n = {int(r["n_scenarios"]): r for _, r in rows.iterrows()}
        return [cell(by_n[n]) if n in by_n else "-" for n in sizes]

    status = (lambda r: _solver_cell(r["status"], r["mip_gap"], r["solve_time_s"], r["note"]))
    first = (lambda r: "-" if pd.isna(r["first_solution_time_s"]) else f"{float(r['first_solution_time_s']):.1f} s")
    in_deficit = (lambda r: "-" if pd.isna(r["out_own_deficit_frequency"])
                  else f"{float(r['out_own_deficit_frequency']):.2f}")
    rows = [["Within ±2 DKK"] + cells(relaxed, status),
            ["  first solution after"] + cells(relaxed, first),
            ["  own choice: in deficit"] + cells(relaxed, in_deficit),
            ["Exact balance"] + cells(exact, status)]
    fig, table_ax, (ax_cost, ax_own, ax_deficit, ax_surplus) = _new_figure(9, [2.4, 1.9, 1.5, 1.5],
                                                                           table_rows=len(rows))
    _table(table_ax, [""] + [f"N = {n}" for n in sizes], rows, [""] * len(rows))
    _recolor_cells(table_ax, [SDP_COLOR, INK_2, INK_2, SDP_COLOR])

    det_color = MODEL_COLORS["DP^det"]
    panels = ((ax_cost, "training_cost", "out_coordinated_cost", "dp_det_in_sample_coordinated_cost",
               "Expected total cost, coordinated", "DKK"),
              (ax_deficit, "training_deficit_frequency", "out_coordinated_deficit_frequency",
               "dp_det_in_sample_deficit_frequency", "Budget deficit (below -0.01 DKK), coordinated",
               "Share of scenarios"),
              (ax_surplus, "training_surplus_frequency", "out_coordinated_surplus_frequency",
               "dp_det_in_sample_surplus_frequency", "Budget surplus above 2 DKK, coordinated", "Share of scenarios"))
    for ax, training, unseen, det_inside, title, unit in panels:
        # N = 1 is drawn on its own, so that no line crosses from the validation into the study
        inside = relaxed[relaxed[det_inside].notna()]
        for part in (inside[inside["n_scenarios"] == 1], inside[inside["n_scenarios"] >= 2]):
            ax.plot(part["n_scenarios"], part[det_inside].astype(float), "-", marker="D", ms=6, color=det_color,
                    lw=1.5, zorder=2)
        if pd.notna(det[unseen]):
            ax.axhline(float(det[unseen]), color=det_color, ls="--", lw=1.5, zorder=1)
        for column, style in ((training, "-"), (unseen, "--")):
            solved = relaxed[relaxed[column].notna()]
            for part in (solved[solved["n_scenarios"] == 1], solved[solved["n_scenarios"] >= 2]):
                ax.plot(part["n_scenarios"], part[column].astype(float), style, marker="o", ms=5, color=SDP_COLOR,
                        zorder=3)
        ax.set_title(title, loc="left", color=INK_2)
        ax.set_ylabel(unit)
        if ax is not ax_cost:
            ax.set_ylim(-0.05, 1.05)
    # Own choice on its own axis: its costs lie about 100 DKK above the coordinated ones
    solved = relaxed[relaxed["out_own_cost"].notna()]
    for part in (solved[solved["n_scenarios"] == 1], solved[solved["n_scenarios"] >= 2]):
        ax_own.plot(part["n_scenarios"], part["out_own_cost"].astype(float), ":", marker="o", ms=5, color=SDP_COLOR,
                    zorder=3)
    if pd.notna(det["out_own_cost"]):
        ax_own.axhline(float(det["out_own_cost"]), color=det_color, ls=":", lw=1.5, zorder=1)
    ax_own.set_title("Expected total cost, own choice: every member chooses alone", loc="left", color=INK_2)
    ax_own.set_ylabel("DKK")
    for ax in (ax_cost, ax_own, ax_deficit, ax_surplus):
        ax.axvline(1.5, color=INK_3, lw=0.8)
    ax_cost.text(1.0, 0.97, "validation", transform=ax_cost.get_xaxis_transform(), ha="center", va="top",
                 fontsize=8, color=INK_2)
    for ax in (ax_cost, ax_own, ax_deficit):
        ax.tick_params(labelbottom=False)
    ax_surplus.set_xticks(sizes)
    ax_surplus.set_xlim(min(sizes) - 0.4, max(sizes) + 0.4)
    ax_surplus.set_xlabel("Training scenarios N (N = 1: the expected preferences, theta = 1)")
    # Filled column by column: stochastic dynamic pricing (and the note) on the left, DP^det on the right
    handles = [Line2D([], [], color=SDP_COLOR, marker="o", ms=5, label="Within ±2 DKK: on the N training scenarios"),
               Line2D([], [], color=SDP_COLOR, marker="o", ms=5, ls="--",
                      label="Within ±2 DKK: on 100 unseen scenarios, coordinated"),
               Line2D([], [], color=SDP_COLOR, marker="o", ms=5, ls=":",
                      label="Within ±2 DKK: on 100 unseen scenarios, own choice"),
               Line2D([], [], color="none", label="* CPU shared with another solve for 7.5 to 8 min"),
               Line2D([], [], color=det_color, marker="D", ms=6, lw=1.5,
                      label=f"{MODEL_NAMES['DP^det']}:\nits prices on the same N training scenarios"),
               Line2D([], [], color=det_color, ls="--", lw=1.5,
                      label=f"{MODEL_NAMES['DP^det']}:\non 100 unseen scenarios, coordinated"),
               Line2D([], [], color=det_color, ls=":", lw=1.5,
                      label=f"{MODEL_NAMES['DP^det']}:\non 100 unseen scenarios, own choice")]
    if n_study["note"].isna().all():
        handles.pop(3)
    fig.legend(handles=handles, loc="outside lower center", ncol=2, fontsize=8)
    fig.suptitle("Stochastic dynamic pricing against the number of training scenarios", x=0.01, ha="left",
                 fontweight="bold")
    return fig


# ---------------------------------------------------------------------------------------------------- sensitivity
def _short_target(info) -> str:
    """The training target in a few words (the full text is in the CSV)."""
    if info["model"] == "DP^det":
        return "budget = 0 at the expected preferences"
    slack = info["budget_slack_dkk"]
    if pd.notna(info["epsilon"]):
        k = math.floor(Fraction(str(info["epsilon"])) * int(info["n_scenarios"]))
        return f"at most {k} of {int(info['n_scenarios'])} outside [-0.01, {slack}] DKK"
    return "E[budget] = 0" if str(slack) == "0" else f"E[budget] within ±{slack} DKK"


def plot_sensitivity(table: pd.DataFrame, n: int) -> plt.Figure:
    """Every policy within ±2 DKK and DP^det at N training scenarios: its expected cost against the risk a variant
    hedges, coordinated: (a) the share of scenarios outside the budget band and (b) CVaR95 of the cost; and (c) the
    cost against CVaR95 under own choice (outside the band it is 1 for every policy). Hollow: on the training
    scenarios (coordinated: the SDP models' own schedules, DP^det's prices replayed on the same draws; own choice:
    every policy's prices replayed on them); filled: on the 100 unseen scenarios; a thin line joins the two points of
    one policy."""
    keys = [key for key, rows in table.groupby("policy_key", sort=False)
            if rows["model"].iloc[0] == "DP^det" or str(rows["budget_slack_dkk"].iloc[0]) != "0"]
    points = []
    for key in keys:
        info = table[table["policy_key"] == key].iloc[0]
        det = info["model"] == "DP^det"   # DP^det has no training schedules of its own: its in-sample replay
        trained = _stage(table, key, IN_SAMPLE, COORDINATED) if det else _stage(table, key, TRAINING)
        inside = {COORDINATED: trained, OWN_CHOICE: _stage(table, key, IN_SAMPLE, OWN_CHOICE)}
        unseen = {tie_break: _stage(table, key, OUT_OF_SAMPLE, tie_break) for tie_break in (COORDINATED, OWN_CHOICE)}
        points.append((info, inside, unseen))

    rows = [[policy_name(info), _short_target(info), _solver_cell(info["status"], info["mip_gap"])]
            for info, _, _ in points]
    fig, table_ax, (ax_band, ax_tail, ax_own) = _table_and_panels(14, len(rows), 3.6, n_panels=3)
    _table(table_ax, ["Policy", "Target on the training scenarios", "Solver"], rows, [""] * len(rows), fontsize=8)
    _recolor_cells(table_ax, [_color(info["model"]) for info, _, _ in points])

    def band(s):
        return float(s["deficit_frequency"]) + float(s["surplus_frequency"])

    def tail(s):
        return float(s["total_cost_cvar95"])

    panels = ((ax_band, "SDP^CC", COORDINATED, band, "ε = 1"),
              (ax_tail, "SDP^CVaR", COORDINATED, tail, "λ = 0"),
              (ax_own, "SDP^CVaR", OWN_CHOICE, tail, "λ = 0"))
    for ax, variant, tie_break, x_of, base_label in panels:
        for info, inside, unseen in points:
            start, end = inside[tie_break], unseen[tie_break]
            if info["model"] not in ("DP^det", "SDP", variant) or start is None:
                continue
            color, marker = _color(info["model"]), MARKERS[info["model"]]
            xs, ys = [x_of(start)], [float(start["expected_total_cost"])]
            if end is not None:
                xs.append(x_of(end))
                ys.append(float(end["expected_total_cost"]))
            ax.plot(xs, ys, color=color, lw=0.8, zorder=1)
            ax.plot(xs[0], ys[0], marker=marker, ms=8, mfc="white", mec=color, mew=1.5, ls="none", zorder=3)
            if len(xs) > 1:
                ax.plot(xs[1], ys[1], marker=marker, ms=8, color=color, ls="none", zorder=3)
            if info["model"] != "DP^det":   # base SDP's label below its point, the variants' above theirs
                base = info["model"] == "SDP"
                ax.annotate(base_label if base else _setting(info), (xs[-1], ys[-1]), xytext=(7, -12 if base else 4),
                            textcoords="offset points", fontsize=8, color=INK_2)
        ax.set_ylabel("Expected total cost (DKK)")
    targets = sorted({math.floor(Fraction(str(info["epsilon"])) * n) for info, _, _ in points
                      if pd.notna(info["epsilon"])})
    for k in targets:   # the targets k/N of the SDP^CC policies
        ax_band.axvline(k / n, color=REFERENCE_GREY, lw=0.8, ls=":", zorder=0)
        ax_band.text(k / n, 1.0, f"{k}/{n}", transform=ax_band.get_xaxis_transform(), ha="center", va="bottom",
                     fontsize=7.5, color=INK_3)
    ax_band.set_xlim(-0.05, 1.05)
    ax_band.set_xlabel("Share of scenarios with a deficit (below -0.01 DKK)\nor a surplus above 2 DKK")
    ax_band.set_title("(a) Few budget violations, coordinated", loc="left", color=INK_2, pad=14)
    for ax, title in ((ax_tail, "(b) Risk-averse, coordinated"),
                      (ax_own, "(c) Risk-averse, own choice: every member chooses alone")):
        ax.set_xlabel("CVaR95 of the total cost:\nthe mean of the costliest 5 % (DKK)")
        ax.set_title(title, loc="left", color=INK_2, pad=14)
    handles = [Line2D([], [], color=_color(model), marker=MARKERS[model], ls="none", ms=8,
                      label=MODEL_NAMES["DP^det"] if model == "DP^det" else FAMILY_NAMES[model])
               for model in MARKERS]
    handles += [Line2D([], [], color=INK_2, marker="o", mfc="white", ls="none", ms=8,
                       label=f"Hollow: on the {n} training scenarios"),
                Line2D([], [], color=INK_2, marker="o", ls="none", ms=8, label="Filled: on 100 unseen scenarios")]
    fig.legend(handles=handles, loc="outside lower center", ncol=3, fontsize=8)
    fig.suptitle(f"Expected cost against the risk each variant hedges, N = {n} training scenarios",
                 x=0.01, ha="left", fontweight="bold")
    return fig


# ---------------------------------------------------------------------------------------------------- distribution
def plot_cost_distribution(table: pd.DataFrame, n: int) -> plt.Figure:
    """The total cost of every policy on the 100 unseen scenarios: a box from p25 to p75, whiskers from p5 to p95,
    the median (line), the mean (circle) and CVaR95 (star), coordinated and with every member choosing alone. The
    exact-balance runs are hollow. The policy names sit above their rows, so the table spans the figure."""
    unseen = table[table["stage"] == OUT_OF_SAMPLE]
    keys = list(dict.fromkeys(unseen["policy_key"]))
    infos = [unseen[unseen["policy_key"] == key].iloc[0] for key in keys]
    rows = []
    for key, info in zip(keys, infos):
        cells = [policy_name(info)]
        for tie_break in (COORDINATED, OWN_CHOICE):
            s = _stage(table, key, OUT_OF_SAMPLE, tie_break)
            cells += ["-", "-"] if s is None else [f"{s['expected_total_cost']:.2f}", f"{s['total_cost_cvar95']:.2f}"]
        rows.append(cells)
    fig, table_ax, (ax_coord, ax_own) = _table_and_panels(11, len(rows), 0.75 * len(keys) + 1.0, sharey=True)
    _table(table_ax, ["Policy", "Mean, coordinated\n(DKK)", "CVaR95, coordinated\n(DKK)",
                      "Mean, own choice\n(DKK)", "CVaR95, own choice\n(DKK)"], rows, [""] * len(rows), fontsize=8)
    _recolor_cells(table_ax, [_color(info["model"]) for info in infos])
    for ax, tie_break, title in ((ax_coord, COORDINATED, "Coordinated: the members' best schedules for the community"),
                                 (ax_own, OWN_CHOICE, "Own choice: every member chooses alone")):
        for i, (key, info) in enumerate(zip(keys, infos)):
            s = _stage(table, key, OUT_OF_SAMPLE, tie_break)
            y, color = -i, _color(info["model"])
            ax.text(0.01, y + 0.42, policy_name(info), transform=ax.get_yaxis_transform(), fontsize=8,
                    color=color, va="center")
            if s is None:
                continue
            hollow = info["model"] != "DP^det" and str(info["budget_slack_dkk"]) == "0"
            ax.plot([s["total_cost_p5"], s["total_cost_p95"]], [y, y], color=color, lw=1.2, zorder=1)
            ax.add_patch(Rectangle((s["total_cost_p25"], y - 0.2), s["total_cost_p75"] - s["total_cost_p25"], 0.4,
                                   facecolor="white" if hollow else to_rgba(color, 0.3), edgecolor=color, lw=1.5,
                                   zorder=2))
            ax.plot([s["total_cost_p50"]] * 2, [y - 0.2, y + 0.2], color=color, lw=2.5, zorder=3)
            ax.plot(s["expected_total_cost"], y, "o", ms=5, mfc="white", mec=INK, mew=1.2, zorder=4)
            ax.plot(s["total_cost_cvar95"], y, "*", ms=9, color=INK, zorder=4)
        ax.set_title(title, loc="left", color=INK_2)
        ax.set_xlabel("Total cost per scenario (DKK)")
        ax.grid(axis="y", visible=False)
        ax.tick_params(left=False, labelleft=False)
        ax.spines["left"].set_visible(False)
    ax_coord.set_ylim(-len(keys) + 0.5, 0.75)
    handles = [Line2D([], [], color=INK_2, lw=1.2, label="5 % to 95 % of the scenarios"),
               Rectangle((0, 0), 1, 1, facecolor=to_rgba(INK_2, 0.3), edgecolor=INK_2, label="25 % to 75 %"),
               Line2D([], [], color=INK_2, lw=2.5, label="Median"),
               Line2D([], [], color=INK, marker="o", mfc="white", ls="none", ms=5, label="Mean"),
               Line2D([], [], color=INK, marker="*", ls="none", ms=9, label="CVaR95: mean of the costliest 5 %")]
    fig.legend(handles=handles, loc="outside lower center", ncol=5)
    fig.suptitle(f"Total cost on 100 unseen scenarios, policies trained on N = {n} scenarios",
                 x=0.01, ha="left", fontweight="bold")
    return fig
