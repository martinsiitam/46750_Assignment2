"""Figures of one solved Q1 model (python main.py --question question1_<model> --visuals).

Four figures per model, each answering one question; the title states the answer:
    imports_vs_cap   when is the feeder cap exceeded, and by how much?       (DSO view)
    prices           which hours are set by the tariffs, which by the cap?   (signals)
    costs            what does each member pay, against no contract (R)?     (who gains)
    load_shift       who shifts load, and in which hours?                    (flexibility)

Colours are fixed per model (MODEL_COLORS) and must be reused in every new figure of the report.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap

from src.models.dispatch import CAP_TOL_KW, DispatchResult

# ---------------------------------------------------------------------------------------------------- style
MODEL_COLORS = {"R": "#2a78d6", "I": "#eb6834", "C": "#1baf7a"}      # categorical slots 1-3 (validated all-pairs)
DISCOMFORT_COLOR = "#6250d6"                                         # violet
PV_COLOR = "#eda100"                                                 # yellow
EXCEED_COLOR = "#e34948"                                             # red
INK, INK_2, INK_3 = "#0b0b0b", "#52514e", "#8c8b86"                  # primary / secondary / muted text
GRID, REF_GREY, NEUTRAL = "#e4e3df", "#9a9993", "#f0efec"
DIVERGING = LinearSegmentedColormap.from_list("blue_grey_red", ["#2a78d6", NEUTRAL, "#e34948"])
HOURS = np.arange(24)
ASSET_ORDER = {"": 0, "PV": 1, "BAT": 2, "PV+BAT": 3}


def _style() -> None:
    plt.rcParams.update({
        "font.size": 9, "axes.titlesize": 10, "axes.labelsize": 9, "figure.titlesize": 11,
        "text.color": INK, "axes.labelcolor": INK_2, "xtick.color": INK_2, "ytick.color": INK_2,
        "axes.edgecolor": INK_3, "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
        "legend.frameon": False, "figure.facecolor": "white", "axes.facecolor": "white",
        "savefig.facecolor": "white", "lines.linewidth": 2.0,
    })


def _color(result: DispatchResult) -> str:
    return MODEL_COLORS.get(result.config.name, INK_2)


def _member_order(members) -> list[str]:
    """Slope class first (c^L ascending), then asset class: none, PV, battery, PV + battery."""
    def key(n):
        arch = members.loc[n, "archetype"]
        assets = arch.split("+", 1)[1] if "+" in arch else ""
        return members.loc[n, "slope"], ASSET_ORDER.get(assets, 9), n
    return sorted(members.index, key=key)


def _slope_breaks(members, order) -> list[float]:
    slopes = [members.loc[n, "slope"] for n in order]
    return [i - 0.5 for i in range(1, len(order)) if slopes[i] != slopes[i - 1]]


def _hour_axis(ax) -> None:
    ax.set_xlim(-0.5, 23.5)
    ax.set_xticks(range(0, 24, 2))
    ax.set_xlabel("Hour of the day")


# ---------------------------------------------------------------------------------------------------- figures
def plot_imports_vs_cap(result: DispatchResult, reference: DispatchResult | None = None):
    h, s, col = result.hourly, result.summary, _color(result)
    imp, exp, cap = h["import"].to_numpy(), h["export"].to_numpy(), h["cap"].to_numpy()
    fig, ax = plt.subplots(figsize=(8, 4.2), layout="constrained")

    # Same tolerance as DispatchResult.summary, so a shaded hour is always a counted hour
    at_cap = np.abs(imp - cap) <= CAP_TOL_KW
    for t in HOURS[at_cap]:
        ax.axvspan(t - 0.5, t + 0.5, color=NEUTRAL, lw=0, zorder=0)
    above = imp - cap > CAP_TOL_KW
    assert int(above.sum()) == s["hours_above_cap"], (
        f"{result.name}: {int(above.sum())} shaded hours vs {s['hours_above_cap']} counted hours above the cap")
    if above.any():
        # One full-width bar per hour from the cap up to the import. (fill_between(where=..., step="mid") drops
        # half an hour at each end of a run and gives isolated hours zero width.)
        ax.bar(HOURS[above], (imp - cap)[above], bottom=cap[above], width=1.0, color=EXCEED_COLOR, alpha=0.25,
               lw=0, label="Import above cap")
    if reference is not None:
        ax.step(HOURS, reference.hourly["import"], where="mid", color=REF_GREY, ls="--", lw=1.5,
                label=f"Import, {reference.name} (no contract)")
    ax.step(HOURS, imp, where="mid", color=col, label=f"Import, {result.name}")
    ax.step(HOURS, -exp, where="mid", color=col, alpha=0.45, lw=1.5, label=f"Export, {result.name} (negative)")
    cap_label = "Feeder cap (no contract: not priced)" if result.config.cap == "none" else "Cap"
    ax.step(HOURS, cap, where="mid", color=INK, ls=(0, (4, 3)), lw=1.2, label=f"{cap_label} {cap.max():.2f} kW")
    ax.axhline(0, color=INK_3, lw=0.8)
    _hour_axis(ax)
    ax.set_ylabel("Power at the DSO meter (kW)")

    if s["hours_above_cap"]:
        title = (f"{result.name}: import exceeds the {s['cap_kW']:.2f} kW cap in {s['hours_above_cap']} h "
                 f"({s['energy_above_cap']:.1f} kWh above), peak {s['peak_import']:.2f} kW")
    elif "hours_shared_cap_binding" in s:
        title = (f"{result.name}: import never exceeds the {s['cap_kW']:.2f} kW cap; "
                 f"the cap binds in {s['hours_shared_cap_binding']} h (grey)")
    else:
        title = (f"{result.name}: import never exceeds the {s['cap_kW']:.2f} kW cap; "
                 f"it is at the cap in {s['hours_at_or_above_community_cap']} h (grey)")
    fig.suptitle(title, x=0.01, ha="left", fontweight="bold")
    fig.legend(loc="outside lower center", ncol=3)
    return fig


def plot_prices(result: DispatchResult, reference: DispatchResult | None = None):
    h, s, col = result.hourly, result.summary, _color(result)
    p = h["price"].to_numpy()
    has_lambda = "internal_price" in h
    has_dual = "cap_dual" in h
    if has_dual:
        fig, (ax, ax2) = plt.subplots(2, 1, figsize=(8, 5.6), sharex=True, layout="constrained",
                                      gridspec_kw={"height_ratios": [2.2, 1]})
    else:
        fig, ax = plt.subplots(figsize=(8, 4.0), layout="constrained")

    ax.step(HOURS, p, where="mid", color=INK_2, lw=1.5, label="Day-ahead price $p_t$")
    tau = "\\tau" if result.config.contract == "none" else "\\tilde\\tau"   # R pays full tariffs (no tilde)
    ax.step(HOURS, p + s["tau_imp"], where="mid", color=REF_GREY, ls="--", lw=1.2,
            label=f"Import price $p_t+{tau}^{{imp}}$ (+{s['tau_imp']:.3f})")
    ax.step(HOURS, p - s["tau_exp"], where="mid", color=REF_GREY, ls=":", lw=1.2,
            label=f"Export price $p_t-{tau}^{{exp}}$ (−{s['tau_exp']:.3f})")
    if has_lambda:
        lam = h["internal_price"].to_numpy()
        ax.step(HOURS, lam, where="mid", color=col, label=f"Internal price $\\lambda_t$ ({result.name})")
        above = int((lam > p + s["tau_imp"] + 1e-6).sum())
        title = f"{result.name}: the internal price exceeds the import price in the {above} h where the cap binds"
    else:
        title = (f"{result.name}: members trade at $p_t$ ± "
                 f"{'full' if result.config.contract == 'none' else 'discounted'} tariffs "
                 f"(+{s['tau_imp']:.3f} / −{s['tau_exp']:.3f} DKK/kWh)")
    if result.config.cap != "none":
        # Excess import pays alpha instead of the tariff (_Meter.tariff_cost = tau u + alpha v): price p_t + alpha
        ax.text(0.99, 0.02, f"Import above the cap costs $p_t+\\alpha$ "
                f"(no tariff; α = {s['alpha']:.0f} DKK/kWh, off the axis)", transform=ax.transAxes, ha="right", va="bottom",
                color=INK_2, fontsize=8)
    ax.set_ylabel("Price (DKK/kWh)")
    if has_dual:
        dual = np.abs(h["cap_dual"].to_numpy())
        ax2.bar(HOURS, dual, width=0.7, color=col)
        ax2.set_ylabel("Cap dual (DKK/kW)")
        ax2.set_title("Value of 1 kW more cap in each hour", loc="left", color=INK_2, fontsize=9)
        _hour_axis(ax2)
    else:
        _hour_axis(ax)
    fig.suptitle(title, x=0.01, ha="left", fontweight="bold")
    fig.legend(loc="outside lower center", ncol=2)
    return fig


def plot_costs(result: DispatchResult, reference: DispatchResult | None = None):
    m, col = result.members, _color(result)
    order = _member_order(m)
    shared = "internal_payment" in m
    grid_col, grid_label = ("internal_payment", "Internal payment (λ settlement)") if shared else ("grid_cost", "Grid bill")
    parts = [("discomfort_cost", "Discomfort", DISCOMFORT_COLOR), ("pv_cost", "PV production cost", PV_COLOR),
             (grid_col, grid_label, col)]

    fig, ax = plt.subplots(figsize=(9, 4.4), layout="constrained")
    x = np.arange(len(order))
    pos, neg = np.zeros(len(order)), np.zeros(len(order))
    for colname, label, color in parts:
        v = m.loc[order, colname].to_numpy()
        bottom = np.where(v >= 0, pos, neg)
        ax.bar(x, v, bottom=bottom, width=0.7, color=color, label=label, edgecolor="white", linewidth=1)
        pos, neg = np.where(v >= 0, pos + v, pos), np.where(v < 0, neg + v, neg)
    total = m.loc[order, "total_cost"].to_numpy()
    ax.scatter(x, total, marker="_", s=260, color=INK, linewidths=2, zorder=3, label=f"Net cost, {result.name}")
    if reference is not None:
        ref = reference.members.loc[order, "total_cost"].to_numpy()
        ax.scatter(x, ref, marker="D", s=26, facecolor="white", edgecolor=INK, linewidths=1.2, zorder=4,
                   label=f"Net cost, {reference.name} (no contract)")
        worse = [n for n, a, b in zip(order, total, ref) if a > b + 1e-6]
        title = (f"{result.name}: {len(worse)} of {len(order)} members pay more than without a contract "
                 f"(dash above diamond)")
    else:
        top = order[int(np.argmax(total))]
        title = f"{result.name}: member costs range {total.min():.1f}–{total.max():.1f} DKK/day; {top} pays most"
    for b in _slope_breaks(m, order):
        ax.axvline(b, color=INK_3, lw=0.8)
    for i0, i1 in zip([-0.5] + _slope_breaks(m, order), _slope_breaks(m, order) + [len(order) - 0.5]):
        ax.text((i0 + i1) / 2, 1.0, f"$c^L$ = {m.loc[order[int(i0 + 0.5)], 'slope']:g}", ha="center", va="bottom",
                transform=ax.get_xaxis_transform(), color=INK_2, fontsize=8)
    ax.axhline(0, color=INK_3, lw=0.8)
    ax.set_xticks(x, order, rotation=45, ha="right")
    ax.set_xlim(-0.6, len(order) - 0.4)
    ax.set_ylabel("Daily cost (DKK)")
    ax.grid(axis="x", visible=False)
    fig.suptitle(title, x=0.01, ha="left", fontweight="bold")
    fig.legend(loc="outside lower center", ncol=3)
    return fig


def plot_load_shift(result: DispatchResult, reference: DispatchResult | None = None):
    m, mh = result.members, result.member_hourly
    order = _member_order(m)
    dev = (mh.assign(dev=mh["load"] - mh["reference"]).pivot(index="member", columns="hour", values="dev")
           .loc[order].to_numpy())
    fig, ax = plt.subplots(figsize=(9, 5.2), layout="constrained")
    im = ax.imshow(dev, aspect="auto", cmap=DIVERGING, vmin=-1.0, vmax=1.0, interpolation="nearest")
    for b in _slope_breaks(m, order):
        ax.axhline(b, color="white", lw=2.5)
    ax.set_yticks(range(len(order)), order)
    ax.set_xticks(range(0, 24, 2))
    ax.set_xlabel("Hour of the day")
    ax.grid(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_visible(False)
    cb = fig.colorbar(im, ax=ax, shrink=0.85, pad=0.01)
    cb.set_label("Load − reference load (kWh)")
    ax.text(1.0, 1.01, "blue: consumes less than preferred · red: more", transform=ax.transAxes, ha="right",
            va="bottom", color=INK_2, fontsize=8)
    cb.outline.set_visible(False)

    total = np.abs(dev).sum()
    by_slope = {}
    for n, row in zip(order, np.abs(dev)):
        by_slope[m.loc[n, "slope"]] = by_slope.get(m.loc[n, "slope"], 0.0) + row.sum()
    if total > 1e-6:
        top = max(by_slope, key=by_slope.get)
        title = (f"{result.name}: {total:.1f} kWh of deviation from the reference; "
                 f"{100 * by_slope[top] / total:.0f}% from the $c^L$ = {top:g} members")
    else:
        title = f"{result.name}: every member keeps its reference profile"
    fig.suptitle(title, x=0.01, ha="left", fontweight="bold")
    return fig


FIGURES = {"imports_vs_cap": plot_imports_vs_cap, "prices": plot_prices, "costs": plot_costs,
           "load_shift": plot_load_shift}


def plot_model(result: DispatchResult, reference: DispatchResult | None, out_dir: Path | str,
               show: bool = False, tag: str = "q1") -> list[Path]:
    """Draw, save (PDF + PNG) and optionally show the four figures of one model."""
    if not show:
        plt.switch_backend("Agg")      # never open windows (scripts, agents, CI)
    _style()
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{tag}_{result.config.name}".replace("^", "").replace(",", "_")
    paths = []
    for name, fn in FIGURES.items():
        fig = fn(result, reference)
        for ext in ("pdf", "png"):
            path = out_dir / f"{stem}_{name}.{ext}"
            fig.savefig(path, dpi=200 if ext == "png" else None)
            paths.append(path)
    if show:
        plt.show()
    plt.close("all")
    return paths


def _save(figs: dict, out_dir: Path | str, show: bool) -> list[Path]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for stem, fig in figs.items():
        for ext in ("pdf", "png"):
            path = out_dir / f"{stem}.{ext}"
            fig.savefig(path, dpi=200 if ext == "png" else None)
            paths.append(path)
    if show:
        plt.show()
    plt.close("all")
    return paths


# ---------------------------------------------------------------------------------------------------- comparison
def plot_compare_benefits(members):
    """Per member: what C's dual settlement gains (> 0) or loses against no contract (R) and against signing alone (I)."""
    order = _member_order(members)
    x = np.arange(len(order))
    w = 0.38
    fig, ax = plt.subplots(figsize=(9, 4.4), layout="constrained")
    b_r = members.loc[order, "benefit_vs_R"].to_numpy()
    b_i = members.loc[order, "benefit_vs_I"].to_numpy()
    ax.bar(x - w / 2, b_r, width=w, color=MODEL_COLORS["R"], label="Benefit of C vs R (no contract)",
           edgecolor="white", linewidth=1)
    ax.bar(x + w / 2, b_i, width=w, color=MODEL_COLORS["I"], label="Benefit of C vs I (signing alone)",
           edgecolor="white", linewidth=1)
    both = members.loc[order, "IR_both"].to_numpy()
    top = np.maximum(b_r, b_i)
    ax.scatter(x[both], top[both] + 1.0, marker="v", s=40, color=MODEL_COLORS["C"], zorder=3,
               label="Gains against both")
    ax.axhline(0, color=INK_3, lw=0.8)
    for b in _slope_breaks(members, order):
        ax.axvline(b, color=INK_3, lw=0.8)
    for i0, i1 in zip([-0.5] + _slope_breaks(members, order), _slope_breaks(members, order) + [len(order) - 0.5]):
        ax.text((i0 + i1) / 2, 1.0, f"$c^L$ = {members.loc[order[int(i0 + 0.5)], 'slope']:g}", ha="center",
                va="bottom", transform=ax.get_xaxis_transform(), color=INK_2, fontsize=8)
    ax.set_xticks(x, order, rotation=45, ha="right")
    ax.set_xlim(-0.6, len(order) - 0.4)
    ax.set_ylabel("Benefit under C's settlement (DKK/day)")
    ax.grid(axis="x", visible=False)
    n_r, n_i, n_b = int(members["IR_R"].sum()), int(members["IR_I"].sum()), int(both.sum())
    names = ", ".join(n for n, f in zip(order, both) if f)
    fig.suptitle(f"C: {n_r} of {len(order)} members gain vs R, {n_i} vs I; only {n_b} gain against both"
                 + (f" ({names})" if n_b <= 4 else ""), x=0.01, ha="left", fontweight="bold")
    fig.legend(loc="outside lower center", ncol=3)
    return fig


def plot_compare_matrix(matrix):
    """Slope x asset class: benefit of C's settlement vs R and vs I. Shows that neither dimension alone decides."""
    from matplotlib.patches import Rectangle

    from src.compare import ASSET_CLASSES
    slopes = sorted(matrix["slope"].unique())
    piv = {b: matrix.pivot(index="slope", columns="asset_class", values=f"benefit_vs_{b}").loc[slopes, ASSET_CLASSES]
           for b in ("R", "I")}
    ir = {b: matrix.pivot(index="slope", columns="asset_class", values=f"IR_{b}").loc[slopes, ASSET_CLASSES]
          for b in ("R", "I")}
    lim = max(abs(piv["R"].to_numpy()).max(), abs(piv["I"].to_numpy()).max())
    cmap = DIVERGING.reversed()                       # blue = gain (> 0), red = loss, grey = 0
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2), layout="constrained")
    for ax, b, label in ((axes[0], "R", "against R (no contract)"), (axes[1], "I", "against I (signing alone)")):
        data = piv[b].to_numpy()
        im = ax.imshow(data, cmap=cmap, vmin=-lim, vmax=lim, aspect="auto")
        for i in range(data.shape[0]):
            for j in range(data.shape[1]):
                v = data[i, j]
                ax.text(j, i, f"{v:+.2f}", ha="center", va="center", fontsize=9,
                        color="white" if abs(v) > 0.6 * lim else INK)
                if bool(ir[b].iloc[i, j]):            # not worse off: bold outline
                    ax.add_patch(Rectangle((j - 0.5, i - 0.5), 1, 1, fill=False, ec=INK, lw=2.2))
        ax.set_xticks(range(len(ASSET_CLASSES)), ASSET_CLASSES)
        ax.set_yticks(range(len(slopes)), [f"$c^L$ = {s:g}" for s in slopes])
        ax.set_title(f"Benefit {label}: {int(ir[b].to_numpy().sum())} of {data.size} not worse off",
                     loc="left", color=INK_2, fontsize=9)
        ax.grid(False)
        for side in ("left", "bottom"):
            ax.spines[side].set_visible(False)
    cb = fig.colorbar(im, ax=axes, shrink=0.85, pad=0.01)
    cb.set_label("Benefit (DKK/day)")
    cb.outline.set_visible(False)
    axes[1].text(1.0, 1.08, "blue: gains · red: loses · outlined: not worse off", transform=axes[1].transAxes,
                 ha="right", va="bottom", color=INK_2, fontsize=8)
    fig.suptitle("C: who gains depends on slope and assets together, and on the outside option", x=0.01,
                 ha="left", fontweight="bold")
    return fig


def plot_compare(res, out_dir: Path | str, show: bool = False) -> list[Path]:
    """Save (and optionally show) the Q1 comparison figures."""
    if not show:
        plt.switch_backend("Agg")
    _style()
    return _save({"q1_compare_benefits": plot_compare_benefits(res.members),
                  "q1_compare_benefit_matrix": plot_compare_matrix(res.matrix)}, out_dir, show)


# ---------------------------------------------------------------------------------------------------- sweeps
def _sweep_title(res) -> str:
    """One sentence per contract model, generated from the break-evens (so the title always matches the CSV)."""
    spec, be = res.spec, res.breakevens
    parts = []
    for m in ("C", "I"):
        b = be[(be["model"] == m) & (be["event"].str.startswith("value_vs_R"))]
        if b.empty:
            continue
        cross = b[b["value"].notna()]
        if len(cross):
            r = cross.iloc[0]
            # approximate: the midpoint of a bisected bracket is not an exact boundary (R-Q1-021)
            side = "above" if r["direction"] == "starts paying" else "below"
            parts.append(f"{m} beats R {side} {spec.symbol}* ≈ {r['value']:.3f}")
        else:
            parts.append(f"{m} {'beats R everywhere' if b.iloc[0]['direction'] == 'always' else 'never beats R'}")
    # A DSO metric that does not move along the sweep is a result too (e.g. beta pays for, but does not buy, flexibility)
    t = res.table[res.table["model"].isin(["I", "C"])]
    flat = all(t.groupby("model")[col].agg(lambda x: x.max() - x.min()).max() < 1e-3
               for col in ("energy_above_cap", "peak_import"))
    if flat:
        parts.append(f"the DSO metrics do not move with {spec.symbol}")
    return "; ".join(parts)


def plot_sweep_figure(res):
    spec, t = res.spec, res.table
    fig, axes = plt.subplots(3, 1, figsize=(8, 8.2), sharex=True, layout="constrained",
                             gridspec_kw={"height_ratios": [1.4, 1, 1]})
    panels = [("total_cost", "Cost (DKK)", "Community view: total economic cost"),
              ("energy_above_cap", "Energy (kWh)", "DSO view: energy imported above the cap"),
              ("peak_import", "Power (kW)", "DSO view: peak import at the connection point")]
    for ax, (col, ylabel, title) in zip(axes, panels):
        ax.set_title(title, loc="left", color=INK_2, fontsize=9)
        for m in ("R", "I", "C"):
            d = t[t["model"] == m].sort_values("value")
            if d.empty:
                continue
            ls = "--" if m == "R" else "-"
            ax.plot(d["value"], d[col], ls, color=MODEL_COLORS[m], marker="o", ms=4, lw=2,
                    label=f"{m}" + (" (no contract)" if m == "R" else (" (individual)" if m == "I" else " (community)")))
        ax.set_ylabel(ylabel)
        ax.axvline(spec.base_value, color=REF_GREY, lw=1.0, ls=":", zorder=0)
    # the cap itself in the peak panel (it moves with f in the cap sweep)
    d_r = t[t["model"] == "R"].sort_values("value")
    axes[2].plot(d_r["value"], d_r["cap_kW"], color=INK, ls=(0, (4, 3)), lw=1.2, label="Cap")
    # break-evens of the community cost
    be = res.breakevens
    crossings = be[be["event"].str.startswith("value_vs_R") & be["value"].notna()].sort_values("value")
    for i, (_, b) in enumerate(crossings.iterrows()):   # staggered vertically so neighbouring labels never collide
        axes[0].axvline(b["value"], color=MODEL_COLORS[b["model"]], ls=":", lw=1.2)
        axes[0].annotate(f"{b['model']} = R at {spec.symbol} ≈ {b['value']:.3f}", (b["value"], 1.0),
                         xycoords=("data", "axes fraction"), xytext=(3, -12 - 13 * i), textcoords="offset points",
                         color=INK_2, fontsize=8)
    axes[0].annotate("base case", (spec.base_value, 0.0), xycoords=("data", "axes fraction"), xytext=(3, 4),
                     textcoords="offset points", color=INK_3, fontsize=8)
    if spec.log_x:
        axes[-1].set_xscale("log")
        ticks = [v for v in (0.25, 0.5, 1, 2, 4, 5, 10, 20) if min(spec.values) <= v <= max(spec.values)]
        axes[-1].set_xticks(ticks, [f"{v:g}" for v in ticks])
        axes[-1].minorticks_off()
    if spec.param == "cap_factor":
        r = d_r.iloc[0]
        k = r["cap_kW"] / r["value"]                      # kW per unit of f
        top = axes[0].secondary_xaxis("top", functions=(lambda f: f * k, lambda c: c / k))
        top.set_xlabel("Cap (kW)", color=INK_2)
    axes[-1].set_xlabel(spec.label)
    fig.suptitle(_sweep_title(res), x=0.01, ha="left", fontweight="bold")
    handles, labels = axes[2].get_legend_handles_labels()
    fig.legend(handles, labels, loc="outside lower center", ncol=4)
    return fig


def plot_sweep(res, out_dir: Path | str, show: bool = False) -> list[Path]:
    """Save (and optionally show) the figure of one contract sweep."""
    if not show:
        plt.switch_backend("Agg")
    _style()
    return _save({f"q1_sweep_{res.spec.name}": plot_sweep_figure(res)}, out_dir, show)
