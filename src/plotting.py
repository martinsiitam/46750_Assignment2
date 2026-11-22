"""Figures for the report (saved when a command is run with --visuals).

    imports_vs_cap   import and export at the DSO meter against the cap, for one model (R, I or C)
    members          every member's daily cost, import and load deviation, for one model (R, I or C)
    prices          C's internal price against the day-ahead price, and the value of the cap in every hour
    member_costs     every member's daily cost under R, I and C
    sweep            total cost (and, for the cap and the penalty, the DSO metrics) of R, I and C along a contract term
    member_benefits  every member's benefit against R under C and the dynamic-pricing steps (Question 2)
    pricing_sweep    total cost and members not worse off than R, for C and the pricing steps along the cap

Every figure has a neutral title that says what is shown; the finding belongs in the report's caption. Where it
helps, a small table of key numbers sits above the plot. Panels that belong together share the x-axis.
People read the figures, so they name the models in plain words (MODEL_NAMES); the code and the CSV files use the
short symbols (R, I, C, DP, DP^BB, ...). The colours of the models are fixed for the whole report (MODEL_COLORS).
"""
from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from src.compare import ASSET_CLASSES, CompareResult, asset_class
from src.experiments import SweepResult
from src.models.config import CAP_TOL_KW, IR_TOL
from src.models.dispatch import DispatchResult
from src.models.pricing import INFEASIBLE, TIME_LIMIT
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
}
EXCEED_COLOR = "#e34948"
INK, INK_2, INK_3 = "#0b0b0b", "#52514e", "#8c8b86"      # primary, secondary and muted text
GRID, REFERENCE_GREY, ROW_SHADE = "#e4e3df", "#9a9993", "#f0efec"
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


def _table(ax, columns: list[str], rows: list[list[str]], models: list[str]) -> None:
    """A small table of key numbers: a header row (labels may use two lines), shaded rows, and the model name (the
    first cell of every row) in the colour of the model in `models`. The model column is just wide enough for the
    longest name; the other columns share the rest."""
    ax.axis("off")
    longest_name = max(len(row[0]) for row in rows)
    model_width = (0.3 + TABLE_CHAR_WIDTH_IN * longest_name) / ax.figure.get_figwidth()
    other_width = (1.0 - model_width) / (len(columns) - 1)
    table = ax.table(cellText=rows, colLabels=columns, loc="center", cellLoc="left", colLoc="left",
                     colWidths=[model_width] + [other_width] * (len(columns) - 1))
    table.auto_set_font_size(False)
    table.set_fontsize(8.5)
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
    """Import and export at the DSO meter in every hour, against the cap. A reference model is drawn in grey:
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
        ax.step(HOURS, reference.hourly["import"], where="mid", color=REFERENCE_GREY, ls="--", lw=1.5, zorder=3,
                label=f"{MODEL_NAMES[reference.name]}: import")
    ax.step(HOURS, imports, where="mid", color=color, label=f"{MODEL_NAMES[result.name]}: import")
    ax.step(HOURS, -exports, where="mid", color=color, alpha=0.45, lw=1.5,
            label=f"{MODEL_NAMES[result.name]}: export (negative)")
    cap_label = "Feeder cap (no contract: not priced)" if result.config.cap == "none" else "Cap"
    ax.step(HOURS, cap, where="mid", color=INK, ls=(0, (4, 3)), lw=1.2, label=f"{cap_label}, {s['cap_kW']:.2f} kW")
    ax.axhline(0, color=INK_3, lw=0.8)
    _hour_axis(ax)
    ax.set_ylabel("Power at the DSO meter (kW)")
    fig.suptitle(f"{MODEL_NAMES[result.name]} · import at the DSO meter", x=0.01, ha="left", fontweight="bold")
    fig.legend(loc="outside lower center", ncol=2)
    return fig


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
