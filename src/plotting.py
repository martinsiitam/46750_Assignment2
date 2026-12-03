"""Figures for the report (saved when a command is run with --visuals).

    imports_vs_cap   import at the DSO meter (export as negative import) against the cap, for one model (R, I or C)
    members          every member's daily cost, import and load deviation, for one model (R, I or C)
    member_flows     every member's import, export, PV production and battery charge and discharge in every hour, for
                     one model on one saved day (a panel per member)
    prices          C's internal price against the day-ahead price, and the value of the cap in every hour
    member_costs     every member's daily cost under R, I and C
    sweep            total cost (and, for the cap and the penalty, the DSO metrics) of R, I and C along a contract term
    member_benefits  every member's benefit against R under C and the dynamic-pricing steps (Question 2)
    member_savings   every member's saving against a chosen baseline model under other models, on one saved day
    pricing_sweep    total cost and members not worse off than R, for C and the pricing steps along the cap
    days             one model on every saved day: the numbers of imports_vs_cap, import against the cap and the price
    days_models      two or more models on every saved day: the same table with a column per model, a panel per model
    above_cap        several models on every saved day: the hours and the peak import above the cap, as bars

Every figure has a neutral title that says what is shown; the finding belongs in the report's caption. Where it
helps, a small table of key numbers sits above the plot. Panels that belong together share the x-axis.
People read the figures, so they name the models in plain words (MODEL_NAMES); the code and the CSV files use the
short symbols (R, I, C, DP, DP^BB, ...). The colours of the models are fixed for the whole report (MODEL_COLORS).
"""
from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.compare import ASSET_CLASSES, CompareResult, asset_class
from src.days import DaysResult
from src.experiments import SweepResult
from src.models.config import CAP_TOL_KW, IR_TOL
from src.models.dispatch import DispatchResult
from src.models.pricing import INFEASIBLE, OPTIMAL, TIME_LIMIT
from src.q2_analysis import PricingCapSweep, PricingComparison

# Colours: one fixed colour per model, in the order of the validated categorical palette (Q1 slots 1-3, the dynamic
# pricing variants slots 4-7). A reference model is always drawn in grey, so two model colours never meet in one plot.
MODEL_COLORS = {
    "R": "#2a78d6",              # blue
    "I": "#eb6834",              # orange
    "C": "#1baf7a",              # aqua
    "DP": "#eda100",             # yellow
    "DP^BB": "#e87ba4",          # magenta
    "DP^BB,IR": "#008300",       # green
    "DP^BB,IR-fee": "#6250d6",   # violet
    "DP^det": "#7a286f",         # dark plum: close to DP^BB's magenta, yet distinct (slot 8 is the red of EXCEED_COLOR)
}
# The plain name of every model, used in the titles, legends and tables of the figures
MODEL_NAMES = {
    "R": "No contract",
    "I": "Individual contracts",
    "C": "Community contract, central dispatch",
    "DP": "Dynamic pricing",
    "DP^BB": "Dynamic pricing, balanced budget",
    "DP^BB,IR": "Dynamic pricing, balanced budget, nobody worse off",
    "DP^BB,IR-fee": "Dynamic pricing, balanced budget, member fees",
    "DP^det": "Dynamic pricing, balanced budget, expected preferences",
}
EXCEED_COLOR = "#e34948"
INK, INK_2, INK_3 = "#0b0b0b", "#52514e", "#8c8b86"      # primary, secondary and muted text
GRID, REFERENCE_GREY, ROW_SHADE = "#e4e3df", "#9a9993", "#f0efec"
PV_FILL = "#dcdbd5"   # the light grey area of the PV production (load and PV are grey: no model owns them)
PV_AVAILABILITY_FILL = "#f7dc8a"   # the pale yellow area of the PV availability under the day-ahead price (plot_days)
# Import and export at the DSO meter are drawn as one line per model: the import minus the export, so an export shows
# as a negative import. Under R and I the meter reading is the sum of the members' meters, so in a few hours one member
# imports while another exports; the line then shows the difference (these hours are all far below the cap).
NET_IMPORT = "import (below zero: export)"
NO_SOLUTION = "No solution found in time"   # the legend label of the x that replaces a bar in above_cap
WITHIN_CAP = "Within the cap all day"       # the legend label of the tick that replaces a bar of zero in above_cap
CHECK_MARK = r"$\checkmark$"                # the tick, as a matplotlib marker
FIGURE_DPI = 200
TABLE_CHAR_WIDTH_IN = 0.075   # width of one bold character in a table, in inches (sizes the model column)
HOURS = np.arange(24)


def _style() -> None:
    plt.rcParams.update({
        "font.size": 9, "axes.titlesize": 9, "axes.labelsize": 9, "figure.titlesize": 12,
        "text.color": INK, "axes.labelcolor": INK_2, "xtick.color": INK_2, "ytick.color": INK_2,
        "axes.edgecolor": INK_3, "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
        "legend.frameon": False, "figure.facecolor": "white", "axes.facecolor": "white",
        "savefig.facecolor": "white", "lines.linewidth": 2.0,
    })


def save_figures(figures: dict[Path, plt.Figure], show: bool) -> list[Path]:
    """Save every figure as PNG; open them in a window only when asked (never in scripts)."""
    for path, fig in figures.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(path, dpi=FIGURE_DPI)
    if show:
        plt.show()
    plt.close("all")
    return list(figures)


def _new_figure(width: float, panel_heights: list[float], table_rows: int = 0):
    """A figure with an optional table on top and one or more panels below that share the x-axis."""
    _style()
    table_height = 0.28 * (table_rows + 2) if table_rows else 0.0   # the header takes two lines
    heights = ([table_height] if table_rows else []) + panel_heights
    fig = plt.figure(figsize=(width, sum(heights) + 0.9), layout="constrained")
    grid = fig.add_gridspec(len(heights), 1, height_ratios=heights)
    table_ax = fig.add_subplot(grid[0]) if table_rows else None
    first = 1 if table_rows else 0
    panels = [fig.add_subplot(grid[first])]
    for row in range(first + 1, len(heights)):
        panels.append(fig.add_subplot(grid[row], sharex=panels[0]))
    return fig, table_ax, panels


def _table(ax, columns: list[str], rows: list[list[str]], models: list[str], fontsize: float = 8.5) -> None:
    """A small table of key numbers: a header row (labels may use two lines), shaded rows, and the model name (the
    first cell of every row) in the colour of the model in `models`. The model column is just wide enough for the
    longest name; the other columns share the rest."""
    ax.axis("off")
    longest_name = max(len(row[0]) for row in rows)
    char_width = TABLE_CHAR_WIDTH_IN * fontsize / 8.5   # TABLE_CHAR_WIDTH_IN is for 8.5 pt
    model_width = (0.3 + char_width * longest_name) / ax.figure.get_figwidth()
    other_width = (1.0 - model_width) / (len(columns) - 1)
    table = ax.table(cellText=rows, colLabels=columns, loc="center", cellLoc="left", colLoc="left",
                     colWidths=[model_width] + [other_width] * (len(columns) - 1))
    table.auto_set_font_size(False)
    table.set_fontsize(fontsize)
    table.scale(1.0, 1.35)
    for (row, col), cell in table.get_celld().items():
        cell.PAD = 0.03   # the space before the text, as a share of the cell width (matplotlib's default is 0.1)
        cell.set_edgecolor("white")
        cell.set_linewidth(2)
        if row == 0:
            cell.set_text_props(color=INK_2, weight="bold")
            cell.set_facecolor("white")
            cell.set_height(cell.get_height() * 1.8)
        else:
            cell.set_facecolor(ROW_SHADE)
            if col == 0:
                cell.set_text_props(color=MODEL_COLORS.get(models[row - 1], INK), weight="bold")


def _dkk(value: float) -> str:
    """An amount with two decimals, without a minus sign on a value that rounds to zero."""
    return f"{round(value, 2) or 0.0:.2f}"


def _hour_axis(ax) -> None:
    ax.set_xlim(-0.5, 23.5)
    ax.set_xticks(range(0, 24, 2))
    ax.set_xlabel("Hour of the day")


def _member_order(members) -> list[str]:
    """Members sorted by disutility slope, then by asset class (none, PV, battery, PV + battery)."""
    order = members[["slope"]].copy()
    order["asset_rank"] = [ASSET_CLASSES.index(asset_class(a)) for a in members["archetype"]]
    return order.sort_values(["slope", "asset_rank"]).index.tolist()


# ---------------------------------------------------------------------------------------------------- one model
def plot_imports_vs_cap(result: DispatchResult, reference: DispatchResult | None = None) -> plt.Figure:
    """The import at the DSO meter in every hour (an export as a negative import), against the cap. A reference model
    is drawn in grey:
    R for I and C, and C for the dynamic-pricing variants. The table also splits the costs of the day:
        members' costs   every member's local cost plus what it pays (its own grid bill, or the manager)
        manager keeps    the manager's budget: the members' payments minus the grid bill ("-" without a manager)
        community cost   the members' local costs plus the grid bill (the total economic cost the models minimise)
    so the members' costs are the community cost plus what the manager keeps."""
    h, s, color = result.hourly, result.summary, MODEL_COLORS[result.name]
    imports, exports, cap = h["import"].to_numpy(), h["export"].to_numpy(), h["cap"].to_numpy()
    shown = [result] + ([reference] if reference is not None else [])
    fig, table_ax, (ax,) = _new_figure(12, [3.6], table_rows=len(shown))

    rows = [[MODEL_NAMES[r.name], f"{r.summary['daily_import']:.1f}", f"{r.summary['peak_import']:.2f}",
             f"{r.summary['hours_above_cap']}", f"{r.summary['energy_above_cap']:.1f}",
             _dkk(r.members["total_cost"].sum()),
             _dkk(r.summary["manager_budget"]) if "manager_budget" in r.summary else "-",
             _dkk(r.summary["total_cost"])] for r in shown]
    _table(table_ax, ["Model", "Daily import\n(kWh)", "Peak import\n(kW)", "Hours above\nthe cap",
                      "Energy above\nthe cap (kWh)", "Members'\ncosts (DKK)", "Manager\nkeeps (DKK)",
                      "Community\ncost (DKK)"], rows, [r.name for r in shown])

    above = imports - cap > CAP_TOL_KW
    if above.any():
        ax.bar(HOURS[above], (imports - cap)[above], bottom=cap[above], width=1.0, color=EXCEED_COLOR, alpha=0.25,
               lw=0, label="Import above the cap")
    if reference is not None:   # drawn on top and dashed, so it stays visible where both models import the same
        ax.step(HOURS, reference.hourly["import"] - reference.hourly["export"], where="mid", color=REFERENCE_GREY,
                ls="--", lw=1.5, zorder=3, label=f"{MODEL_NAMES[reference.name]}: {NET_IMPORT}")
    ax.step(HOURS, imports - exports, where="mid", color=color, label=f"{MODEL_NAMES[result.name]}: {NET_IMPORT}")
    cap_label = "Feeder cap (no contract: not priced)" if result.config.cap == "none" else "Cap"
    ax.step(HOURS, cap, where="mid", color=INK, ls=(0, (4, 3)), lw=1.2, label=f"{cap_label}, {s['cap_kW']:.2f} kW")
    ax.axhline(0, color=INK_3, lw=0.8)
    _hour_axis(ax)
    ax.set_ylabel("Power at the DSO meter (kW)")
    fig.suptitle(f"{MODEL_NAMES[result.name]} · import at the DSO meter", x=0.01, ha="left", fontweight="bold")
    fig.legend(loc="outside lower center", ncol=2)
    return fig


DAY_ROWS = (   # (column of the days table, row label, decimals): the cap and the import against it
    ("cap_kW", "Cap (kW)", 2),
    ("peak_import", "Peak import (kW)", 2),
    ("hours_above_cap", "Hours over cap", 0),
    ("energy_above_cap", "Energy over cap (kWh)", 1),
)


def plot_days(res: DaysResult) -> plt.Figure:
    """One model on every saved day, the days side by side on one time axis. Every day is solved on its own (the
    batteries start again each morning), so the lines stop at midnight. On top, the cap, the peak import and the
    import above the cap on each day; in the middle, the import and export at the DSO meter against that day's cap,
    with the load of all members together; at the bottom, the day-ahead price and the PV availability (on its own
    axis on the right). A day on which the model has no solution shows its status instead. The figure is tall and its
    table, axis labels and ticks large, so it stays readable at the width of an A4 page."""
    t = res.table
    lines = [("", [f"{d.weekday} ({d.day})" for d in res.days])]   # (row label, text above every day)
    if "status" in t:
        status = [d.status.split("\n") for d in res.days]   # the status, then the MIP gap or the time limit
        lines.append(("Solve status", [s[0] for s in status]))
        if any(len(s) > 1 for s in status):
            lines.append(("", [s[1] if len(s) > 1 else "" for s in status]))
    rows = DAY_ROWS + (("total_cost", "Community cost (DKK)", 2),
                       ("manager_budget", "Manager keeps (DKK)", 2))   # "-" for a model without a manager
    red_cells = set()   # the peak imports above the cap, shaded as the import above the cap in the panel
    for column, label, decimals in rows:
        if column == "peak_import":
            red_cells = {(len(lines), i, 0) for i, d in enumerate(res.days) if _above_cap(res, d.day)}
        lines.append((label, [_number_text(t.loc[d.day, column], decimals) for d in res.days]))
    fig, _, (ax_numbers, ax_flow, ax_price) = _new_figure(12, [0.36 * len(lines), 5.2, 2.4])
    _day_numbers(ax_numbers, lines, red_cells=red_cells, fontsize=11)
    _day_flows(ax_flow, res, res.days, load=True)
    ax_flow.tick_params(labelbottom=False)
    ax_pv = _price_and_pv(ax_price, res.days)
    _larger_axis_text([ax_flow, ax_price, ax_pv])
    fig.suptitle(f"{MODEL_NAMES[res.model]} · import at the DSO meter on every day", x=0.01, ha="left",
                 fontweight="bold")
    _day_legend(fig, [ax_flow, ax_price, ax_pv], ncol=3, first=[f"{MODEL_NAMES[res.model]}: {NET_IMPORT}"])
    return fig


def _price_and_pv(ax_price, days: list):
    """The day-ahead price (line) and the PV availability (yellow area, on its own axis on the right) on the given
    days (SavedDay), side by side; returns the PV axis."""
    ax_pv = ax_price.twinx()   # the PV availability, drawn behind the price
    ax_price.set_zorder(ax_pv.get_zorder() + 1)
    ax_price.patch.set_visible(False)
    for i, d in enumerate(days):
        edges = 24 * i + np.arange(25) - 0.5
        ax_pv.stairs(d.pv_ratio, edges, baseline=0, fill=True, color=PV_AVAILABILITY_FILL, lw=0,
                     label="PV availability")
        ax_price.stairs(d.price, edges, baseline=None, color=INK_2, lw=1.5, label="Day-ahead price")
    for i in range(1, len(days)):
        ax_price.axvline(24 * i - 0.5, color=INK_3, lw=0.8)   # midnight between two days
    ax_price.set_ylabel("Day-ahead price\n(DKK/kWh)")
    ax_pv.set_ylim(0, 1)
    ax_pv.set_ylabel("PV availability\n(share of rated power)")
    ax_pv.spines["right"].set_visible(True)
    ax_pv.grid(visible=False)
    _week_axis(ax_price, len(days))
    return ax_pv


def _larger_axis_text(axes: list) -> None:
    """Axis labels and ticks larger than the default 9 pt, for the weekly figures at the width of an A4 page."""
    for ax in axes:
        ax.tick_params(labelsize=10)
        ax.xaxis.label.set_fontsize(11)
        ax.yaxis.label.set_fontsize(11)


def plot_days_models(results: list[DaysResult]) -> plt.Figure:
    """Two or more models on every day saved for all of them, as in plot_days: one table with a column per model under
    every day (in the order given; the cap, the same for all, spans the columns), then one panel per model with its
    import at the DSO meter (an export as a negative import) against the cap and the load of all members together
    under that model, and at the bottom the day-ahead price and the PV availability. All model panels have the same
    scale. The table also gives the community cost and what the manager keeps ("-" without a manager), with no
    decimals with more than two models, for room; a peak
    import above the cap is shaded light red. The coloured bar above each column of the table is the colour of the
    model in its panel. A solve stopped at the time limit says so at the top of its day."""
    shared = [d.day for d in results[0].days if all(d.day in res.table.index for res in results[1:])]
    days = [[d for d in res.days if d.day in shared] for res in results]   # the shared days of every model
    n, k = len(shared), len(results)
    lines = [("", [f"{d.weekday} ({d.day})" for d in days[0]]), ("", [("",) * k] * n)]   # days, colour key
    red_cells = set()   # the peak imports above the cap
    cost_decimals = 2 if k == 2 else 0
    for column, label, decimals in DAY_ROWS + (("total_cost", "Community cost (DKK)", cost_decimals),
                                               ("manager_budget", "Manager keeps (DKK)", cost_decimals)):
        cells = []
        for i, day in enumerate(shared):
            texts = tuple(_number_text(res.table.loc[day, column], decimals) for res in results)
            same_cap = column == "cap_kW" and len(set(texts)) == 1
            cells.append(texts[0] if same_cap else texts)
            if column == "peak_import":
                red_cells |= {(len(lines), i, j) for j, res in enumerate(results) if _above_cap(res, day)}
        lines.append((label, cells))
    fig, _, (ax_numbers, *axes, ax_price) = _new_figure(12, [0.32 * len(lines)] + [2.8 if k == 2 else 2.2] * k
                                                        + [1.8])
    _day_numbers(ax_numbers, lines, header_rows=2, red_cells=red_cells, fontsize=10)   # 10 pt: "37.24" just fits a third of a day
    width = 24 / k
    for i in range(n):   # the colour key: a short bar in the colour of each model above its column
        for j, res in enumerate(results):
            ax_numbers.plot([24 * i - 0.5 + width * j + 2, 24 * i - 0.5 + width * (j + 1) - 2], [1, 1],
                            color=MODEL_COLORS[res.model], lw=3, solid_capstyle="butt")

    for ax in axes[1:]:
        ax.sharey(axes[0])
    for ax, res, model_days in zip(axes, results, days):
        _day_flows(ax, res, model_days, status_on_top=True, load=True, cap_label="Cap")
        ax.set_title(MODEL_NAMES[res.model], loc="left", color=INK_2)
        ax.tick_params(labelbottom=False)
    ax_pv = _price_and_pv(ax_price, days[0])   # the price and PV are the same under every model
    _larger_axis_text(axes + [ax_price, ax_pv])
    names = [MODEL_NAMES[res.model] for res in results]
    fig.suptitle(f"{', '.join(names[:-1])} and {names[-1]} · import and load on every day", x=0.01,
                 ha="left", fontweight="bold")
    model_labels = [f"{name}: {NET_IMPORT}" for name in names]
    _day_legend(fig, axes + [ax_price, ax_pv], ncol=3, first=model_labels)
    return fig


def plot_above_cap(results: list[DaysResult], days: list[str]) -> plt.Figure:
    """Several models on the given days: the hours with the import above the cap (top) and the peak import above the
    cap (bottom), one bar per model and day. The peak above the cap is the day's peak import minus that day's cap,
    zero when the import stays within it; the cap changes from day to day, so this difference is what compares. The
    table on top sums up the days shown, with the members worse off than with no contract on at least one day
    (DaysResult.worse_off_than_R). A model within the cap all day has a tick in its colour in place of the bar,
    a model without a solution an x, a day not run a note, and its numbers in the table say how many days were
    solved. The figure is made for a presentation, so unlike the report figures its title gives the finding."""
    tables = [res.table.reindex(days) for res in results]   # a day not run is a row of NaN
    hours = [t["hours_above_cap"] for t in tables]
    peak_above = [(t["peak_import"] - t["cap_kW"]).clip(lower=0) for t in tables]
    rows = []
    for res, h, p in zip(results, hours, peak_above):
        solved = h.notna().sum()
        covered = "" if solved == len(days) else f" ({solved} of {len(days)} days solved)"
        worse = "-" if res.model == "R" else f"{len(res.worse_off_than_R)} of {res.n_members}{covered}"
        rows.append([MODEL_NAMES[res.model], f"{h.sum():.0f}{covered}", f"{p.max():.1f}{covered}", worse])
    period = "a week" if len(days) == 7 else f"over {len(days)} days"
    fig, table_ax, (ax_hours, ax_peak) = _new_figure(12, [2.8, 2.8], table_rows=len(results))
    _table(table_ax, ["Model", f"Hours above the cap\n({period})", "Highest peak above\nthe cap (kW)",
                      "Members worse off than with\nno contract on any day"], rows, [res.model for res in results],
           fontsize=9.5)   # 9.5 pt: the last header just fits its column

    x = np.arange(len(days))
    width = 0.8 / len(results)
    for k, (res, h, p) in enumerate(zip(results, hours, peak_above)):
        offset = (k - (len(results) - 1) / 2) * width   # the models side by side within each day
        ax_hours.bar(x + offset, h, width=width, color=MODEL_COLORS[res.model], edgecolor="white", linewidth=1,
                     label=MODEL_NAMES[res.model])
        ax_peak.bar(x + offset, p, width=width, color=MODEL_COLORS[res.model], edgecolor="white", linewidth=1)
        for i, day in enumerate(days):
            if h[day] > 0:
                continue
            for ax in (ax_hours, ax_peak):   # in place of the bar: a tick, an x or a note
                if h[day] == 0:   # within the cap all day
                    ax.plot(x[i] + offset, 0.06, marker=CHECK_MARK, ms=8, color=MODEL_COLORS[res.model],
                            transform=ax.get_xaxis_transform(), clip_on=False)
                elif day in res.table.index:   # solved without a solution
                    ax.plot(x[i] + offset, 0.06, marker="x", ms=7, mew=2, color=MODEL_COLORS[res.model],
                            transform=ax.get_xaxis_transform(), clip_on=False)
                else:
                    ax.text(x[i] + offset, 0.03, "not run", transform=ax.get_xaxis_transform(), rotation=90,
                            ha="center", va="bottom", fontsize=7, color=INK_3)
    if any((h == 0).any() for h in hours):
        ax_hours.plot([], [], ls="none", marker=CHECK_MARK, ms=8, color=INK_2, label=WITHIN_CAP)
    if any(h.isna().any() and set(h.index[h.isna()]) & set(res.table.index) for res, h in zip(results, hours)):
        ax_hours.plot([], [], "x", ms=7, mew=2, color=INK_2, label=NO_SOLUTION)
    for ax in (ax_hours, ax_peak):
        ax.grid(axis="x", visible=False)   # a vertical line would cut through the bars of a day
    ax_hours.set_ylabel("Hours above the cap")
    ax_peak.set_ylabel("Peak import above\nthe cap (kW)")
    weekday = {d.day: d.weekday for res in results for d in res.days}
    ax_peak.set_xticks(x, [weekday[day] for day in days])
    ax_hours.tick_params(labelbottom=False)
    _larger_axis_text([ax_hours, ax_peak])
    fig.suptitle("DSO benefits from central control but individuals can't be guaranteed to achieve better outcomes",
                 x=0.01, ha="left", fontweight="bold", fontsize=13)
    handles, labels = ax_hours.get_legend_handles_labels()
    order = sorted(range(len(labels)), key=lambda k: labels[k] in (WITHIN_CAP, NO_SOLUTION))   # models, then marks
    fig.legend([handles[k] for k in order], [labels[k] for k in order], loc="outside lower center",
               ncol=3, fontsize=10)   # three long model names per row: 10 pt is the most that fits
    return fig


def _day_flows(ax, res: DaysResult, days: list, status_on_top: bool = False, load: bool = False,
               cap_label: str | None = None) -> None:
    """The import of one model at the DSO meter (an export as a negative import) on the given days (SavedDay), side by
    side, against each day's cap, with the import above the cap in red. With load, also the load of all members
    together (grey line). A day without a solution shows its status and its cap; with status_on_top, a solve stopped at the time
    limit writes its status at the top. cap_label replaces the cap's own label (which says when the cap is not
    priced), so that several models in one figure share one legend entry for it."""
    color = MODEL_COLORS[res.model]
    if cap_label is None:
        cap_label = "Feeder cap (no contract: not priced)" if res.model == "R" else "Cap"
    for i, d in enumerate(days):
        edges = 24 * i + np.arange(25) - 0.5   # the hours of day i on the week axis
        if d.hourly is None:   # the status, with the day's cap still drawn (it is set from the data, not the solve)
            cap = res.table.loc[d.day, "cap_kW"]
            if not np.isnan(cap):
                ax.stairs(np.full(24, cap), edges, baseline=None, color=INK, ls=(0, (4, 3)), lw=1.2, label=cap_label)
            ax.text(24 * i + 11.5, 0.5, d.status, transform=ax.get_xaxis_transform(), ha="center", va="center",
                    color=INK_3)
            continue
        if status_on_top and d.status not in ("", OPTIMAL):
            ax.text(24 * i + 11.5, 0.97, d.status, transform=ax.get_xaxis_transform(), ha="center", va="top",
                    fontsize=8, color=INK_2)
        imports, exports, cap = (d.hourly[column].to_numpy() for column in ("import", "export", "cap"))
        if load:   # drawn first, so the import lies on top where it equals the load
            ax.stairs(d.hourly["load"], edges, baseline=None, color=INK_3, lw=1.2, label="Aggregated load")
        above = imports - cap > CAP_TOL_KW
        if above.any():
            ax.bar(24 * i + HOURS[above], (imports - cap)[above], bottom=cap[above], width=1.0, color=EXCEED_COLOR,
                   alpha=0.25, lw=0, label="Import above the cap")
        ax.stairs(imports - exports, edges, baseline=None, color=color, lw=2.0,
                  label=f"{MODEL_NAMES[res.model]}: {NET_IMPORT}")
        ax.stairs(cap, edges, baseline=None, color=INK, ls=(0, (4, 3)), lw=1.2, label=cap_label)
    for i in range(1, len(days)):
        ax.axvline(24 * i - 0.5, color=INK_3, lw=0.8)   # midnight between two days
    ax.axhline(0, color=INK_3, lw=0.8)
    ax.set_ylabel("Power (kW)" if load else "Power at the DSO meter (kW)")


def _week_axis(ax, n_days: int) -> None:
    """The hours of n_days days side by side, with ticks every 6 hours of each day."""
    ax.set_xlim(-0.5, 24 * n_days - 0.5)
    ax.set_xticks([24 * i + hour for i in range(n_days) for hour in (0, 6, 12, 18)],
                  [str(hour) for _ in range(n_days) for hour in (0, 6, 12, 18)])
    ax.set_xlabel("Hour of the day")


def _day_legend(fig, axes: list, ncol: int, first: list[str] = ()) -> None:
    """One legend below the figure; every day adds the same entries, so each label is kept once. The labels in first
    come first, in that order; the others follow in the order they were drawn."""
    unique = {}
    for ax in axes:
        handles, labels = ax.get_legend_handles_labels()
        for label, handle in zip(labels, handles):
            unique.setdefault(label, handle)
    labels = [label for label in first if label in unique] + [label for label in unique if label not in first]
    fig.legend([unique[label] for label in labels], labels, loc="outside lower center", ncol=ncol,
               fontsize=11)   # as the axis labels of the weekly figures


def _day_numbers(ax, lines: list, header_rows: int = 1, red_cells: set = frozenset(), fontsize: float = 8.5) -> None:
    """The table above the days: one row per quantity, given as (row label, one cell per day). A cell is one text,
    centred above the day, or a tuple with one text per model, which splits the day into that many columns. The first
    header_rows rows are headers (the days), in bold and without shading. The cells in red_cells, given as (row, day,
    model column), are shaded light red, as the import above the cap in the panels. fontsize sets the text and the
    row labels."""
    for row, (_, cells) in enumerate(lines):
        if row >= header_rows:   # shaded rows with a white gap between them, as in _table
            ax.axhspan(row - 0.45, row + 0.45, color=ROW_SHADE, lw=0)
        for i, cell in enumerate(cells):
            texts = cell if isinstance(cell, tuple) else (cell,)
            width = 24 / len(texts)
            for j, text in enumerate(texts):
                if (row, i, j) in red_cells:
                    ax.bar(24 * i - 0.5 + width * (j + 0.5), 0.9, bottom=row - 0.45, width=width, color=EXCEED_COLOR,
                           alpha=0.25, lw=0)
                size = fontsize if row >= header_rows else min(fontsize, 10)   # bold day names fit up to 10 pt
                ax.text(24 * i - 0.5 + width * (j + 0.5), row, text, ha="center", va="center", fontsize=size,
                        color=INK_2 if row < header_rows else INK, weight="bold" if row < header_rows else "normal")
                if j > 0:   # the white gap between the columns of two models
                    ax.vlines(24 * i - 0.5 + width * j, row - 0.5, row + 0.5, color="white", lw=2)
    for i in range(1, len(lines[0][1])):
        ax.axvline(24 * i - 0.5, color="white", lw=3)   # the white gap between the columns of two days
    ax.set_yticks(range(len(lines)), [label for label, _ in lines])
    ax.set_ylim(len(lines) - 0.5, -0.5)   # the header on top
    ax.grid(visible=False)
    ax.spines[:].set_visible(False)
    ax.tick_params(left=False, bottom=False, labelbottom=False, labelsize=fontsize)


def _above_cap(res: DaysResult, day: str) -> bool:
    """Whether the model's peak import on that day is above the day's cap (False without a solution)."""
    return bool(res.table.loc[day, "peak_import"] > res.table.loc[day, "cap_kW"] + CAP_TOL_KW)


def _number_text(value: float, decimals: int) -> str:
    """A number with the given decimals, "-" when there is none, and no minus sign on a value that rounds to zero."""
    return "-" if np.isnan(value) else f"{round(value, decimals) or 0.0:.{decimals}f}"


OWN_CAP_ROWS = (   # (column of the member table, row label, number format), shown under individual contracts
    ("cap_kW", "Own cap (kW)", "{:.2f}"),
    ("hours_above_cap", "Hours above own cap", "{:.0f}"),
    ("energy_above_cap", "Import above own cap (kWh)", "{:.2f}"),
)


def plot_members(result: DispatchResult) -> plt.Figure:
    """Every member's daily cost, daily import and load deviation under one model (R, I or C). Under C the members
    sit behind the shared meter: the cost is the settled cost (local cost plus payment to the manager), and the flow
    is the member's positive net demand, which it takes from the community and not from the DSO. Under I, rows of
    numbers below the bars give each member's own cap, the hours in which its import is above it, and that energy."""
    m, color = result.members, MODEL_COLORS[result.name]
    order = _member_order(m)
    behind_shared_meter = result.config.metering == "shared"
    flow = "positive net demand" if behind_shared_meter else "import"
    flow_label = "Positive net\ndemand (kWh)" if behind_shared_meter else "Daily import\n(kWh)"
    has_own_cap = "cap_kW" in m
    fig, _, panels = _new_figure(10, [1.8, 1.8, 1.8] + ([0.9] if has_own_cap else []))

    bar_panels = (("total_cost", "Daily cost\n(DKK)"), ("import", flow_label),
                  ("load_deviation_kWh", "Load deviation\n(kWh)"))
    for ax, (column, ylabel) in zip(panels, bar_panels):
        ax.bar(np.arange(len(order)), m.loc[order, column], width=0.7, color=color, edgecolor="white", linewidth=1)
        ax.axhline(0, color=INK_3, lw=0.8)
        ax.set_ylabel(ylabel)
        _member_axis(ax, m, order, slope_labels=ax is panels[0])
    if has_own_cap:
        _member_numbers(panels[-1], m, order)
        _member_axis(panels[-1], m, order, slope_labels=False)
    for ax in panels[:-1]:
        ax.tick_params(labelbottom=False)
    fig.suptitle(f"{MODEL_NAMES[result.name]} · cost, {flow} and load deviation of every member", x=0.01, ha="left",
                 fontweight="bold")
    return fig


def plot_member_flows(name: str, members: pd.DataFrame, member_hourly: pd.DataFrame, day: str) -> plt.Figure:
    """Every member's flows in every hour under one model on one day, one panel per member: a row per disutility
    slope and a column per asset class (none, PV, battery, PV + battery). What flows into the member is drawn above
    zero (import, PV production, battery discharge) and what flows out below zero (export, battery charge), so the
    five flows never hide each other. Behind the shared meter (C and the pricing models) the member has no meter of
    its own: its import and export are what it takes from and gives to the community."""
    order = _member_order(members)
    color = MODEL_COLORS[name]
    if "internal_payment" in members:   # only the models with a shared meter settle the members internally
        exchange = "From the community (above zero), to the community (below zero)"
    else:
        exchange = "Import (above zero), export (below zero)"
    _style()
    fig, axes = plt.subplots(4, 4, figsize=(14, 9.5), sharex=True, sharey=True, layout="constrained")
    for ax, member in zip(axes.flat, order):
        h = member_hourly[member_hourly["member"] == member].sort_values("hour")
        ax.fill_between(HOURS, h["pv"], step="mid", color=PV_FILL, lw=0, label="PV production")
        ax.step(HOURS, h["import"], where="mid", color=color, label=exchange)
        ax.step(HOURS, -h["export"], where="mid", color=color)
        ax.step(HOURS, h["discharge"], where="mid", color=INK_2, ls="--", lw=1.5,
                label="Battery discharge (above zero), charge (below zero)")
        ax.step(HOURS, -h["charge"], where="mid", color=INK_2, ls="--", lw=1.5)
        ax.axhline(0, color=INK_3, lw=0.8)
        ax.set_title(f"{member} · slope {members.loc[member, 'slope']:g} DKK/kWh", loc="left")
    for ax in axes[-1]:
        _hour_axis(ax)
        ax.set_xticks(range(0, 24, 4))   # fewer ticks than _hour_axis, because the panels are narrow
    for ax in axes[:, 0]:
        ax.set_ylabel("Power (kW)")
    fig.suptitle(f"{MODEL_NAMES[name]} · flows of every member on day {day[1:]}", x=0.01, ha="left",
                 fontweight="bold")
    fig.legend(*axes.flat[0].get_legend_handles_labels(), loc="outside lower center", ncol=3)
    return fig


def _member_numbers(ax, members, order: list[str]) -> None:
    """A small table inside the figure: one row per quantity in OWN_CAP_ROWS, one number above every member."""
    for row, (column, _, number_format) in enumerate(OWN_CAP_ROWS):
        for position, value in enumerate(members.loc[order, column]):
            ax.text(position, row, number_format.format(value), ha="center", va="center", fontsize=8)
    ax.set_yticks(range(len(OWN_CAP_ROWS)), [label for _, label, _ in OWN_CAP_ROWS])
    ax.set_ylim(len(OWN_CAP_ROWS) - 0.5, -0.5)   # the first row on top
    ax.grid(visible=False)
    ax.spines[["left", "bottom"]].set_visible(False)
    ax.tick_params(left=False, bottom=False)


def plot_prices(result: DispatchResult, reference: DispatchResult | None = None) -> plt.Figure:
    """The price the members pay in every hour, against the day-ahead price (with the discounted import and export
    prices around it). For C this is the internal price, and a second panel shows the value of one more kW of cap.
    For a dynamic-pricing variant it is the posted price, with C's internal price in grey for comparison, and the
    second panel shows the manager's earnings in every hour next to C's (a MILP has no duals, so no cap value)."""
    h, s, color = result.hourly, result.summary, MODEL_COLORS[result.name]
    p = h["price"].to_numpy()
    has_cap_values = "cap_dual" in h
    shown = [result] + ([reference] if reference is not None else [])
    fig, table_ax, panels = _new_figure(11, [3.2, 1.6], table_rows=len(shown))
    ax_price, ax_lower = panels

    # Total cost = local cost + grid bill; manager keeps = member payments - grid bill
    rows = [[MODEL_NAMES[r.name], _dkk(r.summary["total_cost"]), _dkk(r.summary["local_cost"]),
             _dkk(r.summary["grid_bill"]), _dkk(r.summary["payments"]), _dkk(r.summary["manager_budget"])]
            for r in shown]
    _table(table_ax, ["Model", "Total cost\n(DKK)", "Local cost\n(DKK)", "Grid bill\n(DKK)",
                      "Member payments\n(DKK)", "Manager\nkeeps (DKK)"], rows, [r.name for r in shown])

    ax_price.step(HOURS, p + s["tau_imp"], where="mid", color=REFERENCE_GREY, ls=":", lw=1.2,
                  label="Import price (day-ahead + discounted import tariff)")
    ax_price.step(HOURS, p, where="mid", color=INK_2, lw=1.5, label="Day-ahead price")
    ax_price.step(HOURS, p - s["tau_exp"], where="mid", color=REFERENCE_GREY, ls=(0, (1, 3)), lw=1.2,
                  label="Export price (day-ahead - discounted export tariff)")
    if reference is not None:   # drawn on top and dashed, so it stays visible where both prices are equal
        ax_price.step(HOURS, reference.hourly["internal_price"], where="mid", color=REFERENCE_GREY, ls="--", lw=1.5,
                      zorder=3, label=f"{MODEL_NAMES[reference.name]}: internal price")
    price_name = "posted price" if reference is not None else "internal price"
    ax_price.step(HOURS, h["internal_price"], where="mid", color=color,
                  label=f"{MODEL_NAMES[result.name]}: {price_name}")
    ax_price.set_ylabel("Price (DKK/kWh)")

    if has_cap_values:
        ax_lower.bar(HOURS, np.abs(h["cap_dual"].to_numpy()), width=0.7, color=color, edgecolor="white", linewidth=1,
                     label="Value of 1 kW more cap")
        ax_lower.set_ylabel("Cap value (DKK/kW)")
    else:
        # Manager earnings per hour: > 0 the manager keeps money, < 0 it pays out more than the grid bill
        width = 0.4 if reference is not None else 0.7
        offset = width / 2 if reference is not None else 0.0
        ax_lower.bar(HOURS - offset, h["manager_earnings"], width=width, color=color, edgecolor="white", linewidth=1,
                     label=f"{MODEL_NAMES[result.name]}: manager earnings")
        if reference is not None:
            ax_lower.bar(HOURS + offset, reference.hourly["manager_earnings"], width=width, color=REFERENCE_GREY,
                         edgecolor="white", linewidth=1, label=f"{MODEL_NAMES[reference.name]}: manager earnings")
        ax_lower.axhline(0, color=INK_3, lw=0.8)
        ax_lower.set_ylabel("Manager earnings (DKK)")
    ax_price.tick_params(labelbottom=False)
    _hour_axis(ax_lower)
    title = "internal price and value of the cap" if has_cap_values else "posted price and manager earnings"
    fig.suptitle(f"{MODEL_NAMES[result.name]} · {title}", x=0.01, ha="left", fontweight="bold")
    fig.legend(loc="outside lower center", ncol=2)
    return fig


# ---------------------------------------------------------------------------------------------------- comparison
def plot_member_costs(res: CompareResult) -> plt.Figure:
    """Every member's daily cost under R, I and C (under C: its local cost plus its payment to the manager)."""
    m = res.members
    order = _member_order(m)
    fig, table_ax, (ax,) = _new_figure(10, [3.8], table_rows=3)

    not_worse_off_than_R = {
        "R": "-",
        "I": str(int((m["cost_I"] <= m["cost_R"] + IR_TOL).sum())),
        "C": str(int(m["IR_R"].sum())),
    }
    rows = []
    for name, result in (("R", res.R), ("I", res.I), ("C", res.C)):
        rows.append([MODEL_NAMES[name], f"{result.summary['total_cost']:.2f}", f"{result.summary['local_cost']:.2f}",
                     f"{result.summary['grid_bill']:.2f}", not_worse_off_than_R[name]])
    _table(table_ax, ["Model", "Total cost\n(DKK)", "Local cost\n(DKK)", "Grid bill\n(DKK)",
                      "Members not worse off\nthan with no contract"], rows, ["R", "I", "C"])

    x = np.arange(len(order))
    width = 0.27
    for k, (name, column) in enumerate((("R", "cost_R"), ("I", "cost_I"), ("C", "settled_C"))):
        ax.bar(x + (k - 1) * width, m.loc[order, column], width=width, color=MODEL_COLORS[name],
               edgecolor="white", linewidth=1, label=MODEL_NAMES[name])
    ax.axhline(0, color=INK_3, lw=0.8)
    _member_axis(ax, m, order)
    ax.set_ylabel("Daily cost (DKK)")
    fig.suptitle("Daily cost of every member", x=0.01, ha="left", fontweight="bold")
    fig.legend(loc="outside lower center", ncol=3)
    return fig


def _member_axis(ax, members, order: list[str], slope_labels: bool = True) -> None:
    """Member names on the x-axis, a thin line between the four slope classes and the slope written above each
    (only above the top panel when several panels share the x-axis)."""
    slopes = members.loc[order, "slope"].to_numpy()
    for i in range(1, len(order)):
        if slopes[i] != slopes[i - 1]:
            ax.axvline(i - 0.5, color=INK_3, lw=0.8)
    for slope in np.unique(slopes) if slope_labels else []:
        centre = np.mean(np.flatnonzero(slopes == slope))
        ax.text(centre, 1.0, f"disutility slope {slope:g} DKK/kWh", ha="center", va="bottom",
                transform=ax.get_xaxis_transform(), color=INK_2, fontsize=8)
    ax.set_xticks(np.arange(len(order)), order, rotation=45, ha="right")
    ax.set_xlim(-0.6, len(order) - 0.4)
    ax.grid(axis="x", visible=False)


# ---------------------------------------------------------------------------------------------------- Question 2
PRICING_SHOWN = ("C", "DP^BB", "DP^BB,IR", "DP^BB,IR-fee")   # the models in the Question 2 figures, step by step


def plot_member_benefits(res: PricingComparison) -> plt.Figure:
    """Every member's benefit against R (cost under R minus its cost under the model; in the fee step, its cost after
    the fee) under C and the pricing steps. A bar below zero is a member that is worse off than without a contract."""
    m, s = res.members, res.summary
    order = _member_order(m)
    shown = [name for name in PRICING_SHOWN if f"cost_{name}" in m]
    fig, table_ax, (ax,) = _new_figure(11, [3.8], table_rows=len(shown))

    rows = [[MODEL_NAMES[name], _dkk(s.loc[name, "total_cost"]), f"{int(s.loc[name, 'n_IR_R'])}",
             _dkk(s.loc[name, "shortfall_vs_R"]), f"{int(s.loc[name, 'n_IR_I'])}"] for name in shown]
    _table(table_ax, ["Model", "Total cost\n(DKK)", "Not worse off than\nno contract", "Loss of worse-off\nmembers (DKK)",
                      "Not worse off than\nindividual contracts"], rows, shown)

    x = np.arange(len(order))
    width = 0.8 / len(shown)
    for k, name in enumerate(shown):
        cost = m["cost_after_fee"] if name == "DP^BB,IR-fee" else m[f"cost_{name}"]
        benefit = (m["cost_R"] - cost).loc[order]
        ax.bar(x + (k - (len(shown) - 1) / 2) * width, benefit, width=width, color=MODEL_COLORS[name],
               edgecolor="white", linewidth=1, label=MODEL_NAMES[name])
    ax.axhline(0, color=INK_3, lw=0.8)
    _member_axis(ax, m, order)
    ax.set_ylabel("Benefit against no contract (DKK/day)")
    fig.suptitle("Benefit of every member against no contract", x=0.01, ha="left", fontweight="bold")
    fig.legend(loc="outside lower center", ncol=2)
    return fig


def plot_member_savings(baseline: str, base: pd.DataFrame, models: dict[str, pd.DataFrame | None],
                        day: str) -> plt.Figure:
    """Every member's daily saving against the baseline model under each of the other models, on one day: its cost
    under the baseline minus its cost under the model ("cost" of load_members: after the fee for DP^BB,IR-fee), so a
    bar above zero is a member better off. The table on top counts the members worse off and sums the savings; a
    model without a solution that day has no bars and says so in the table."""
    order = _member_order(base)
    savings = {name: (base["cost"] - m["cost"]).loc[order] for name, m in models.items() if m is not None}
    rows = [[MODEL_NAMES[name], NO_SOLUTION, "-"] if name not in savings else
            [MODEL_NAMES[name], f"{int((savings[name] < -IR_TOL).sum())} of {len(order)}", _dkk(savings[name].sum())]
            for name in models]
    against = MODEL_NAMES[baseline].lower()
    fig, table_ax, (ax,) = _new_figure(12, [3.8], table_rows=len(models))
    _table(table_ax, ["Model", f"Members worse off than\n{against}", "Saving of all\nmembers (DKK)"], rows,
           list(models))

    x = np.arange(len(order))
    width = 0.8 / len(savings)
    for k, (name, saving) in enumerate(savings.items()):
        ax.bar(x + (k - (len(savings) - 1) / 2) * width, saving, width=width, color=MODEL_COLORS[name],
               edgecolor="white", linewidth=1, label=MODEL_NAMES[name])
    ax.axhline(0, color=INK_3, lw=0.8)
    _member_axis(ax, base, order)
    ax.set_ylabel(f"Saving against {against}\n(DKK/day)")
    fig.suptitle(f"Every member's saving against {against} on day {day[1:]}", x=0.01, ha="left", fontweight="bold")
    fig.legend(loc="outside lower center", ncol=2)
    return fig


NO_SOLUTION_Y = -3.5   # height of the "no solution" band below the member counts in the cap-sweep figure
NO_SOLUTION_OFFSET = {"DP^BB": -0.04, "DP^BB,IR": 0.0, "DP^BB,IR-fee": 0.04}   # side by side, so none is hidden


def plot_pricing_cap_sweep(res: PricingCapSweep) -> plt.Figure:
    """Total cost (top) and members not worse off than R (bottom) of C and the pricing steps along the cap factor.
    The fee step returns DP^BB's solution wherever it is solved, so it is shown in the bottom panel only; DP^BB,IR
    is drawn as markers, because it exists only where one uniform price can make everybody IR. How each solve ended
    is shown as well: a hollow marker is the best solution found when the time limit was reached (its MIP gap is
    written next to it), and a step without a solution is marked in a band below the member counts, with a cross
    when it is proven infeasible and a question mark when none was found in time."""
    t = res.table
    fig, _, (ax_cost, ax_ir) = _new_figure(8, [2.8, 2.6])
    r = t[t["model"] == "R"].sort_values("cap_factor")
    ax_cost.plot(r["cap_factor"], r["total_cost"], "--", color=MODEL_COLORS["R"], marker="o", ms=4,
                 label=MODEL_NAMES["R"])
    for name in PRICING_SHOWN:
        d = t[t["model"] == name].sort_values("cap_factor")
        color = MODEL_COLORS[name]
        uniform_ir = name == "DP^BB,IR"
        style = dict(color=color, marker="s" if uniform_ir else "o", ms=7 if uniform_ir else 4,
                     ls="none" if uniform_ir else "-", zorder=3 if uniform_ir else 2)
        axes = (ax_cost, ax_ir) if name != "DP^BB,IR-fee" else (ax_ir,)
        for ax in axes:
            column = "total_cost" if ax is ax_cost else "n_IR_R"
            ax.plot(d["cap_factor"], d[column], label=MODEL_NAMES[name] if ax is ax_ir else None, **style)
            stopped = d[d["status"] == TIME_LIMIT]
            ax.plot(stopped["cap_factor"], stopped[column], ls="none", marker=style["marker"], ms=style["ms"] + 2,
                    mfc="white", mec=color, mew=1.5, zorder=4)
            if ax is ax_cost:
                for _, row in stopped.iterrows():
                    ax.annotate(f"gap {row['mip_gap']:.0%}", (row["cap_factor"], row["total_cost"]),
                                xytext=(7, -3), textcoords="offset points", fontsize=8, color=INK_2)
        unsolved = d[d["total_cost"].isna()]
        for _, row in unsolved.iterrows():
            marker = "x" if row["status"] == INFEASIBLE else "$?$"
            ax_ir.plot(row["cap_factor"] + NO_SOLUTION_OFFSET[name], NO_SOLUTION_Y, ls="none", marker=marker,
                       color=color, ms=8, mew=2)
    # Legend entries for the solve outcomes
    ax_ir.plot([], [], ls="none", marker="o", mfc="white", mec=INK_2, mew=1.5, label="Best solution at the time limit")
    ax_ir.plot([], [], ls="none", marker="x", color=INK_2, mew=2, label="No solution: proven infeasible")
    ax_ir.plot([], [], ls="none", marker="$?$", color=INK_2, ms=8, label="No solution found in time")
    for ax in (ax_cost, ax_ir):
        ax.axvline(1.3, color=REFERENCE_GREY, lw=1.0, ls=":", zorder=0)
    ax_cost.set_title("Community: total cost", loc="left", color=INK_2)
    ax_cost.set_ylabel("Total cost (DKK)")
    ax_cost.tick_params(labelbottom=False)
    ax_ir.set_title("Members not worse off than with no contract", loc="left", color=INK_2)
    ax_ir.set_ylabel("Members")
    ax_ir.axhline((NO_SOLUTION_Y - 0.5) / 2, color=INK_3, lw=0.8)   # separates the band from the counts
    ax_ir.set_yticks([NO_SOLUTION_Y, 0, 4, 8, 12, 16], ["no solution", "0", "4", "8", "12", "16"])
    ax_ir.set_ylim(NO_SOLUTION_Y - 1.5, 17)
    ax_ir.set_xlabel(r"Cap energy factor $f$ (cap = $f$ $\times$ daily import with no contract / 24 h; "
                     "base case 1.3, dotted)")
    fig.suptitle("Dynamic pricing along the cap", x=0.01, ha="left", fontweight="bold")
    fig.legend(loc="outside lower center", ncol=2)
    return fig


# ---------------------------------------------------------------------------------------------------- sweeps
SWEEP_PANELS = {
    "total_cost": ("Total cost (DKK)", "Community: total cost"),
    "energy_above_cap": ("Energy (kWh)", "DSO: energy imported above the cap"),
    "peak_import": ("Power (kW)", "DSO: peak import"),
}
LOG_X_TICKS = (0.25, 0.5, 1, 2, 5, 10, 20)   # the labelled x-ticks of a sweep drawn on a log axis (the penalty)


def plot_sweep(res: SweepResult) -> plt.Figure:
    """The metrics of R, I and C at every value of the swept contract term (one panel per metric)."""
    spec, t = res.spec, res.table
    fig, _, axes = _new_figure(8, [2.6] * len(spec.panels))
    for ax, metric in zip(axes, spec.panels):
        ylabel, title = SWEEP_PANELS[metric]
        for name in ("R", "I", "C"):
            d = t[t["model"] == name].sort_values("value")
            ax.plot(d["value"], d[metric], "--" if name == "R" else "-", color=MODEL_COLORS[name], marker="o",
                    ms=4, lw=2, label=MODEL_NAMES[name])
        if metric == "peak_import":
            d = t[t["model"] == "R"].sort_values("value")
            ax.plot(d["value"], d["cap_kW"], color=INK, ls=(0, (4, 3)), lw=1.2, label="Cap")
        ax.axvline(spec.base_value, color=REFERENCE_GREY, lw=1.0, ls=":", zorder=0, label="Base case")
        ax.set_title(title, loc="left", color=INK_2)
        ax.set_ylabel(ylabel)
    if spec.log_x:   # plain numbers on the ticks instead of powers of ten
        axes[-1].set_xscale("log")
        axes[-1].set_xticks(LOG_X_TICKS, [f"{tick:g}" for tick in LOG_X_TICKS])
        axes[-1].minorticks_off()
    axes[-1].set_xlabel(spec.label)
    for ax in axes[:-1]:
        ax.tick_params(labelbottom=False)
    fig.suptitle(f"Sensitivity to the {spec.title}", x=0.01, ha="left", fontweight="bold")
    handles, labels = axes[-1].get_legend_handles_labels()
    fig.legend(handles, labels, loc="outside lower center", ncol=len(labels))
    return fig
