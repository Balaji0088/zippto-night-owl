"""
Generate publication-grade Matplotlib charts for the Zippto Night Owl
1-Page CFO Memo and Full Analytical Report (saved to reports/charts/).
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
MART_DIR = ROOT / "data" / "mart"
CHART_DIR = ROOT / "reports" / "charts"
CHART_DIR.mkdir(parents=True, exist_ok=True)

# Executive palette (deep slate + amber + teal + coral)
NAVY = "#0F172A"
SLATE = "#334155"
MUTED = "#64748B"
GRID = "#E2E8F0"
AMBER = "#F59E0B"
TEAL = "#0D9488"
CORAL = "#E11D48"
INDIGO = "#4F46E5"
SKY = "#0284C7"
BG = "#FFFFFF"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "axes.edgecolor": GRID,
    "axes.linewidth": 0.9,
    "axes.grid": True,
    "grid.color": GRID,
    "grid.linewidth": 0.6,
    "grid.alpha": 0.8,
    "axes.axisbelow": True,
    "figure.facecolor": BG,
    "axes.facecolor": BG,
    "text.color": NAVY,
    "axes.labelcolor": SLATE,
    "xtick.color": SLATE,
    "ytick.color": SLATE,
})


def load_inputs():
    with open(MART_DIR / "results_summary.json", "r", encoding="utf-8") as f:
        summary = json.load(f)
    orders_post = pd.read_parquet(MART_DIR / "orders_post_launch.parquet")
    hour_audit = pd.read_parquet(MART_DIR / "hour_audit.parquet")
    cohort = pd.read_parquet(MART_DIR / "cohort_retention.parquet")
    return summary, orders_post, hour_audit, cohort


def chart_01_tz_proof(hour_audit: pd.DataFrame):
    hours = np.arange(24)
    app = hour_audit[hour_audit["source_system"] == "app"].set_index("hour")[["raw_cnt", "ist_cnt"]].reindex(hours, fill_value=0)
    leg = hour_audit[hour_audit["source_system"] == "legacy_pos"].set_index("hour")[["raw_cnt", "ist_cnt"]].reindex(hours, fill_value=0)

    app_pct = app["ist_cnt"] / app["ist_cnt"].sum() * 100
    leg_raw_pct = leg["raw_cnt"] / leg["raw_cnt"].sum() * 100
    leg_ist_pct = leg["ist_cnt"] / leg["ist_cnt"].sum() * 100

    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.2), sharey=True)
    for ax in axes:
        ax.axvspan(-0.5, 3.5, color=INDIGO, alpha=0.08, label="Night Window (00-04 IST)")
        ax.axvspan(3.5, 5.5, color="#94A3B8", alpha=0.14, label="Closed (04-06 IST)")

    axes[0].plot(hours, app_pct, marker="o", ms=4, lw=2.2, color=TEAL, label="App (IST native)")
    axes[0].plot(hours, leg_raw_pct, marker="s", ms=4, lw=2.0, ls="--", color=CORAL, label="legacy_pos (Raw UTC — WRONG)")
    axes[0].set_title("BEFORE Fix: Shifted by −5h30m", fontsize=11.5, fontweight="bold", pad=10, color=CORAL)
    axes[0].set_xlabel("Hour of Day")
    axes[0].set_ylabel("Share of Delivered Orders (%)")
    axes[0].set_xticks(range(0, 24, 2))
    axes[0].legend(fontsize=8, loc="upper left", frameon=True, facecolor="white", edgecolor=GRID)

    axes[1].plot(hours, app_pct, marker="o", ms=4, lw=2.2, color=TEAL, label="App (IST native)")
    axes[1].plot(hours, leg_ist_pct, marker="s", ms=4, lw=2.0, ls="--", color=AMBER, label="legacy_pos (+05:30 IST — FIXED)")
    axes[1].set_title("AFTER Fix: Exact Alignment & 04–06 Closure Gap", fontsize=11.5, fontweight="bold", pad=10, color=TEAL)
    axes[1].set_xlabel("Hour of Day (IST)")
    axes[1].set_xticks(range(0, 24, 2))
    axes[1].legend(fontsize=8, loc="upper left", frameon=True, facecolor="white", edgecolor=GRID)

    fig.suptitle("Timezone Forensic Proof: 102,224 Raw UTC Rows (legacy_pos) Misclassified 12,071 Post-Launch Orders",
                 fontsize=12.5, fontweight="bold", y=1.02)
    plt.tight_layout()
    fig.savefig(CHART_DIR / "01_tz_alignment_proof.png", dpi=220, bbox_inches="tight")
    plt.close(fig)


def chart_02_cm_waterfall(summary: dict):
    q6 = {r["daypart"]: r for r in summary["questions"]["q6_cm_per_order"]}
    day, night = q6["Day"], q6["Night"]

    labels = ["Net Rev\n(22% GM+Fee)", "Rider\nCost", "Packaging", "Store Fixed\n(₹2.3k/sn)", "Contribution\nMargin"]
    day_vals = [day["avg_net_revenue"], -day["avg_rider_cost"], -day["avg_packaging_cost"], 0.0, day["cm_per_order"]]
    night_vals = [night["avg_net_revenue"], -night["avg_rider_cost"], -night["avg_packaging_cost"], -night["avg_store_cost"], night["cm_per_order"]]

    fig, axes = plt.subplots(1, 2, figsize=(11.2, 4.3), sharey=True)
    for ax, vals, title, accent in [
        (axes[0], day_vals, f"Day Orders (n={day['orders']:,}) — Margin Positive", TEAL),
        (axes[1], night_vals, f"Night Orders (n={night['orders']:,}) — Losing ₹21.52/Order", CORAL),
    ]:
        running = 0.0
        bottoms, heights, colors = [], [], []
        for i, v in enumerate(vals):
            if i == 0:
                bottoms.append(0)
                heights.append(v)
                colors.append(SKY)
                running = v
            elif i == len(vals) - 1:
                bottoms.append(min(0, v))
                heights.append(abs(v))
                colors.append(TEAL if v >= 0 else CORAL)
            else:
                new_r = running + v
                bottoms.append(min(running, new_r))
                heights.append(abs(v))
                colors.append("#FB7185" if v < 0 else TEAL)
                running = new_r

        bars = ax.bar(range(len(labels)), heights, bottom=bottoms, color=colors, width=0.58, edgecolor="white", lw=1)
        ax.axhline(0, color=NAVY, lw=1.0)
        for i, (b, h, v) in enumerate(zip(bottoms, heights, vals)):
            if i == len(labels) - 1:
                ypos = v + 5 if v >= 0 else v - 10
                lbl_txt = f"+₹{v:.1f}" if v >= 0 else f"−₹{abs(v):.1f}"
                ax.text(i, ypos, lbl_txt, ha="center", va="bottom" if v >= 0 else "top", fontsize=9.5, fontweight="bold", color=TEAL if v >= 0 else CORAL)
            elif i == 0:
                ax.text(i, b + h + 4, f"₹{v:.1f}", ha="center", va="bottom", fontsize=9, fontweight="bold", color=NAVY)
            else:
                if abs(v) > 0.01:
                    ax.text(i, b + h + 3, f"−₹{abs(v):.1f}", ha="center", va="bottom", fontsize=8.5, color=SLATE)
                else:
                    ax.text(i, 3, "₹0", ha="center", va="bottom", fontsize=8.5, color=MUTED)

        ax.set_xticks(range(len(labels)))
        ax.set_xticklabels(labels, fontsize=8.5)
        ax.set_title(title, fontsize=10.8, fontweight="bold", color=accent, pad=10)
        ax.set_ylim(-55, 170)

    axes[0].set_ylabel("₹ per Delivered Order")
    fig.suptitle("Unit Economics Bridge (Since Launch, Cleaned IST Data): Fixed Store Cost & Night Rider Pay Wipe Out Night Margin",
                 fontsize=11.8, fontweight="bold", y=1.02)
    plt.tight_layout()
    fig.savefig(CHART_DIR / "02_cm_waterfall_day_vs_night.png", dpi=220, bbox_inches="tight")
    plt.close(fig)


def chart_03_city_breakeven(orders_post: pd.DataFrame):
    pn = orders_post[orders_post["is_night"]].copy()
    city_exp = pn.groupby(["city", "experiment_group"]).agg(
        orders=("order_id", "count"),
        cm_po=("cm_order", "mean"),
        var_cm=("cm_before_store", "mean"),
        store_po=("allocated_store_cost", "mean"),
    ).reset_index()

    # Combined store-night density
    opsn_map = pn.groupby("city")["order_id"].count() / 224.0
    city_exp["opsn"] = city_exp["city"].map(opsn_map)

    fig, ax = plt.subplots(figsize=(10.5, 4.8))
    ax.axhline(0, color=NAVY, lw=1.1, zorder=2)
    ax.axvline(37.1, color=TEAL, lw=1.3, ls="--", alpha=0.85, label="Control (₹25 fee) Breakeven: 37.1 ord/store-night")
    ax.axvline(61.7, color=CORAL, lw=1.1, ls=":", alpha=0.75, label="Free Delivery Breakeven: 61.7 ord/store-night")

    # Theoretical curves (using avg control/free var CM across all cities)
    x = np.linspace(18, 56, 200)
    ctrl_var = pn[pn["experiment_group"] == "control"]["cm_before_store"].mean()
    free_var = pn[pn["experiment_group"] == "free_delivery"]["cm_before_store"].mean()
    ax.plot(x, ctrl_var - 2300 / x, color=TEAL, alpha=0.35, lw=2.0, label="Paid ₹25 Curve")
    ax.plot(x, free_var - 2300 / x, color=CORAL, alpha=0.35, lw=2.0, label="Free Delivery ₹0 Curve")

    for _, r in city_exp.iterrows():
        is_ctrl = r["experiment_group"] == "control"
        color = TEAL if is_ctrl else CORAL
        marker = "o" if is_ctrl else "D"
        ax.scatter(r["opsn"], r["cm_po"], s=140, color=color, marker=marker, edgecolor="white", lw=1.5, zorder=5)
        # Smart non-overlapping offsets so Hyderabad & Gurugram never collide
        dx = -28 if r["city"] == "Hyderabad" else (30 if r["city"] == "Gurugram" else 0)
        dy = 12 if is_ctrl else -14
        va = "bottom" if is_ctrl else "top"
        ax.annotate(f"{r['city']}\n({'+' if r['cm_po']>=0 else '−'}₹{abs(r['cm_po']):.1f})",
                    (r["opsn"], r["cm_po"]),
                    xytext=(dx, dy),
                    textcoords="offset points",
                    ha="center", va=va, fontsize=8.3, fontweight="bold", color=color,
                    arrowprops=dict(arrowstyle="-", color=color, lw=0.7, alpha=0.5) if dx != 0 else None)

    # Connect pairs with arrows
    for city in opsn_map.index:
        sub = city_exp[city_exp["city"] == city].set_index("experiment_group")
        ax.annotate("", xy=(sub.loc["free_delivery", "opsn"], sub.loc["free_delivery", "cm_po"]),
                    xytext=(sub.loc["control", "opsn"], sub.loc["control", "cm_po"]),
                    arrowprops=dict(arrowstyle="->", color=MUTED, lw=1.0, alpha=0.6))

    ax.fill_between([18, 56], 0, 25, color=TEAL, alpha=0.05)
    ax.fill_between([18, 56], -78, 0, color=CORAL, alpha=0.04)
    ax.set_xlim(18, 54)
    ax.set_ylim(-76, 24)
    ax.set_xlabel("Night Orders per Store-Night (4 Night Stores × 56 Nights = 224/City)", fontsize=10)
    ax.set_ylabel("Contribution Margin per Night Order (₹)", fontsize=10)
    ax.set_title("The Hidden Story: Bengaluru & Mumbai Nights Are ALREADY Profitable Without the Free-Delivery Subsidy",
                 fontsize=11.5, fontweight="bold", pad=12)

    handles = [
        plt.Line2D([0], [0], marker="o", color="w", label="Control (₹25 delivery fee)", markerfacecolor=TEAL, markersize=9),
        plt.Line2D([0], [0], marker="D", color="w", label="Free Delivery (₹0 fee)", markerfacecolor=CORAL, markersize=8),
        plt.Line2D([0], [0], color=TEAL, ls="--", lw=1.4, label="Control Breakeven (37.1 ord/store-night)"),
    ]
    ax.legend(handles=handles, loc="lower right", fontsize=8.5, frameon=True, facecolor="white", edgecolor=GRID)
    plt.tight_layout()
    fig.savefig(CHART_DIR / "03_city_quadrant_breakeven.png", dpi=220, bbox_inches="tight")
    plt.close(fig)


def chart_04_novelty_decay(summary: dict):
    wk = pd.DataFrame(summary["experiment"]["weekly_novelty"])
    reg = summary["experiment"]["novelty_regression"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.3))

    x = wk["week_num"].values
    ax1.plot(x, wk["free_opu"], marker="o", lw=2.4, color=AMBER, label="Free Delivery (n=21,098)")
    ax1.plot(x, wk["ctrl_opu"], marker="s", lw=2.4, color=TEAL, label="Control ₹25 Fee (n=20,902)")
    ax1.fill_between(x, wk["ctrl_opu"], wk["free_opu"], where=wk["free_opu"] >= wk["ctrl_opu"], color=AMBER, alpha=0.14)
    ax1.set_xticks(x)
    ax1.set_xticklabels([f"W{w}\n{d[5:]}" for w, d in zip(x, wk["week_start"])], fontsize=8)
    ax1.set_ylabel("Night Orders per Assigned User")
    ax1.set_title("Weekly Night Orders / User by Group", fontsize=11, fontweight="bold", pad=10)
    ax1.legend(fontsize=8.5, loc="upper right", frameon=True, facecolor="white", edgecolor=GRID)

    bar_colors = [AMBER if v > 15 else (SKY if v > 0 else CORAL) for v in wk["lift_pct"]]
    bars = ax2.bar(x, wk["lift_pct"], color=bar_colors, width=0.62, edgecolor="white")
    y_fit = reg["slope_pp_per_week"] * x + reg["intercept"]
    ax2.plot(x, y_fit, ls="--", lw=2.0, color=NAVY,
             label=f"Trend: {reg['slope_pp_per_week']:+.2f} pp/wk (R²={reg['r_squared']:.2f}, p={reg['p_value']:.4f})")
    ax2.axhline(0, color=NAVY, lw=1.0)
    for b, v in zip(bars, wk["lift_pct"]):
        ypos = v + 1.0 if v >= 0 else v - 3.2
        ax2.text(b.get_x() + b.get_width() / 2, ypos, f"{v:+.1f}%", ha="center", fontsize=8, fontweight="bold")
    ax2.set_xticks(x)
    ax2.set_xticklabels([f"W{w}" for w in x], fontsize=8.5)
    ax2.set_ylabel("Free Delivery Lift vs Control (%)")
    ax2.set_ylim(-6, 44)
    ax2.set_title("Textbook Novelty Decay → ZERO Lift by Week 16", fontsize=11, fontweight="bold", pad=10, color=CORAL)
    ax2.legend(fontsize=8.3, loc="upper right", frameon=True, facecolor="white", edgecolor=GRID)

    fig.suptitle("Experiment Readout (M4): Free Delivery Bought a Temporary Spike (+36.6% → −0.03%), Not a Lasting Habit",
                 fontsize=12, fontweight="bold", y=1.02)
    plt.tight_layout()
    fig.savefig(CHART_DIR / "04_novelty_decay_curve.png", dpi=220, bbox_inches="tight")
    plt.close(fig)


def chart_05_forest_plot(summary: dict):
    all_t = summary["experiment"]["itt_tests"] + summary["experiment"]["conditional_tests"]
    keep = [
        "Pre-launch Orders/User (Placebo)",
        "Night Conversion Rate (ITT)",
        "Night Orders/User (ITT)",
        "Night Repeat >=2/User (ITT)",
        "Frequency (Orders/Night Buyer)",
        "Night AOV (GMV/Order)",
        "Day Orders/User (Spillover)",
        "Total Orders/User (Day+Night)",
        "Night Var CM/User (excl. store)",
        "Total Var CM/User (Day+Night)",
    ]
    rows = []
    for k in keep:
        r = next(x for x in all_t if x["metric"] == k)
        c = r["control_mean"]
        # Convert to relative % effect + 95% CI in %
        rows.append({
            "label": k.replace(" (ITT)", "").replace(" (excl. store)", ""),
            "pct": r["abs_diff"] / c * 100,
            "lo": r["ci_low"] / c * 100,
            "hi": r["ci_high"] / c * 100,
            "sig": r["significant_95"],
            "p": r["p_value"],
        })
    rows = rows[::-1]

    fig, ax = plt.subplots(figsize=(10.2, 4.9))
    ax.axvline(0, color=NAVY, lw=1.2, ls="--")
    for i, r in enumerate(rows):
        color = MUTED if not r["sig"] else (TEAL if r["pct"] > 0 else CORAL)
        if "Var CM" in r["label"]:
            color = CORAL if r["pct"] < 0 else TEAL
        ax.plot([r["lo"], r["hi"]], [i, i], color=color, lw=2.6, solid_capstyle="round")
        ax.scatter(r["pct"], i, color=color, s=75, zorder=5, edgecolor="white", lw=1.0)
        p_txt = "p<0.001" if r["p"] < 0.001 else f"p={r['p']:.3f}"
        ax.text(max(r["hi"], 0) + 1.5 if r["pct"] >= 0 else r["hi"] + 1.5, i,
                f"{r['pct']:+.1f}% ({p_txt})", va="center", fontsize=8.0,
                color=color, fontweight="bold" if r["sig"] else "normal")

    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([r["label"] for r in rows], fontsize=9)
    ax.set_xlabel("Relative Effect: Free Delivery vs Control (%, 95% Welch CI)")
    ax.set_xlim(-40, 32)
    ax.set_title("A/B Test Treatment Effects (N = 42,000 Assigned Users, SRM p = 0.34): Volume Up, Margin Down, Day Spillover Null",
                 fontsize=11, fontweight="bold", pad=12)

    handles = [
        mpatches.Patch(color=TEAL, label="Stat. Sig. Positive (p<0.05)"),
        mpatches.Patch(color=CORAL, label="Stat. Sig. Negative (p<0.05)"),
        mpatches.Patch(color=MUTED, label="Not Statistically Significant"),
    ]
    ax.legend(handles=handles, loc="upper left", fontsize=8.2, frameon=True, facecolor="white", edgecolor=GRID)
    plt.tight_layout()
    fig.savefig(CHART_DIR / "05_experiment_forest_plot.png", dpi=220, bbox_inches="tight")
    plt.close(fig)


def chart_06_cohort_and_policy(cohort: pd.DataFrame, summary: dict):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.8, 4.4), gridspec_kw={"width_ratios": [1.15, 1.0]})

    # Left: Cohort Retention Heatmap
    piv = cohort.pivot(index="cohort_wk", columns="wk_offset", values="customer_id").fillna(0)
    pct = piv.div(piv[0], axis=0) * 100
    mask = np.zeros_like(pct.values, dtype=bool)
    for i, wk in enumerate(pct.index):
        for j, off in enumerate(pct.columns):
            if wk + off > 16:
                mask[i, j] = True
    display = np.where(mask, np.nan, pct.values)
    im = ax1.imshow(display, cmap="YlGnBu", aspect="auto", vmin=15, vmax=50)
    ax1.set_xticks(range(len(pct.columns)))
    ax1.set_xticklabels([f"W+{int(c)}" for c in pct.columns], fontsize=8.5)
    ax1.set_yticks(range(len(pct.index)))
    ax1.set_yticklabels([f"Week {int(r)}" for r in pct.index], fontsize=8.5)
    for i in range(display.shape[0]):
        for j in range(display.shape[1]):
            if not np.isnan(display[i, j]):
                val = display[i, j]
                txt_col = "white" if val > 38 or val == 100 else NAVY
                ax1.text(j, i, f"{val:.0f}%", ha="center", va="center", fontsize=7.5, fontweight="bold", color=txt_col)
    ax1.set_title("Night Customer Retention (% Active by Week Offset)", fontsize=10.5, fontweight="bold", pad=10)
    ax1.set_xlabel("Weeks Since First Night Order")
    ax1.grid(False)

    # Right: Annualized Strategic Action Plan Bridge (₹ Lakhs / Year) — sourced from results_summary.json
    pb = summary["policy_bridge"]
    status_quo = pb["status_quo_yr_lakhs"]
    gain_end_free = pb["gain_end_free_yr_lakhs"]
    gain_pause_gh = pb["gain_pause_hyd_gur_yr_lakhs"]
    gain_trim_promo = pb["gain_cut_night15_yr_lakhs"]
    gain_mum_opt = pb["gain_mum_4to3_yr_lakhs"]
    final_val = pb["target_run_rate_yr_lakhs"]
    total_swing = pb["total_swing_yr_lakhs"]

    cats = ["Status Quo\n(All 4 Cities)", "End Free\nDelivery", "Pause HYD\n& GUR*", "Cut NIGHT15\nPromo", "MUM 4→3\nStores", "Target Run\nRate / Yr"]
    vals = [status_quo, gain_end_free, gain_pause_gh, gain_trim_promo, gain_mum_opt, final_val]
    bottoms, heights, colors = [], [], []
    run = 0.0
    for i, v in enumerate(vals):
        if i == 0:
            bottoms.append(v); heights.append(-v); colors.append(CORAL); run = v
        elif i == len(vals) - 1:
            bottoms.append(0); heights.append(v); colors.append(TEAL)
        else:
            nr = run + v
            bottoms.append(min(run, nr)); heights.append(abs(v)); colors.append(TEAL if v > 0 else CORAL); run = nr

    ax2.bar(range(len(cats)), heights, bottom=bottoms, color=colors, width=0.58, edgecolor="white")
    ax2.axhline(0, color=NAVY, lw=1.0)
    for i, (b, h, v) in enumerate(zip(bottoms, heights, vals)):
        if i == 0:
            ax2.text(i, v - 2.2, f"−₹{abs(v):.1f}L", ha="center", va="top", fontsize=8.0, fontweight="bold", color=CORAL)
        elif i == len(vals) - 1:
            ax2.text(i, v + 1.5, f"+₹{v:.1f}L", ha="center", va="bottom", fontsize=8.5, fontweight="bold", color=TEAL)
        else:
            ax2.text(i, b + h + 1.2, f"+₹{v:.1f}L", ha="center", va="bottom", fontsize=7.8, color=SLATE, fontweight="bold")
    ax2.set_xticks(range(len(cats)))
    ax2.set_xticklabels(cats, fontsize=7.5)
    ax2.set_ylabel("Annualized Night CM (₹ Lakhs / Yr)")
    ax2.set_ylim(-50, 22)
    ax2.set_title(f"Path to Profitable Nights: +₹{total_swing:.1f}L/Yr Swing", fontsize=10.5, fontweight="bold", pad=10, color=TEAL)

    fig.suptitle("Habit Exists (~32% Weekly Retention), So Fix Unit Economics Instead of Killing Nights Completely",
                 fontsize=12, fontweight="bold", y=1.02)
    plt.tight_layout()
    fig.savefig(CHART_DIR / "06_cohort_retention_and_policy.png", dpi=220, bbox_inches="tight")
    plt.close(fig)


def main():
    summary, orders_post, hour_audit, cohort = load_inputs()
    chart_01_tz_proof(hour_audit)
    chart_02_cm_waterfall(summary)
    chart_03_city_breakeven(orders_post)
    chart_04_novelty_decay(summary)
    chart_05_forest_plot(summary)
    chart_06_cohort_and_policy(cohort, summary)
    print(f"✅ Generated 6 publication charts in {CHART_DIR}:")
    for p in sorted(CHART_DIR.glob("*.png")):
        print(f"  - {p.name:36s} ({p.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
