"""
Zippto Night Owl — Production ETL & Analytics Pipeline (DuckDB + SciPy)
-----------------------------------------------------------------------
Reads raw Zippto CSV/JSON files (from --raw-dir / ZIPPTO_RAW_DIR env var,
./data/raw, or official CloudFront zip download), executes
sql/01_clean_pipeline.sql and sql/04_experiment_readout.sql in DuckDB,
verifies M1–M4 metrics and Q1–Q12 answers, and writes lightweight Parquet +
JSON marts to data/mart/ for Streamlit dashboard loading.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import urllib.request
import zipfile
from pathlib import Path
from typing import Dict, Any, Optional

import duckdb
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
MART_DIR = ROOT / "data" / "mart"
SQL_DIR = ROOT / "sql"
DATASET_URL = "https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip"

REQUIRED_FILES = [
    "orders.csv",
    "customers.csv",
    "stores.csv",
    "riders.csv",
    "experiment_assignment.csv",
    "cost_rider_by_hour.csv",
    "cost_sheet.json",
]


def resolve_raw_dir(raw_dir_override: Optional[Path] = None) -> Path:
    """Locate raw dataset via CLI override, ZIPPTO_RAW_DIR env var, ./data/raw, or official URL."""
    candidates = []
    if raw_dir_override is not None:
        candidates.append(raw_dir_override)
    env_dir = os.environ.get("ZIPPTO_RAW_DIR")
    if env_dir:
        candidates.append(Path(env_dir).expanduser())
    candidates.append(RAW_DIR)

    for candidate in candidates:
        if candidate.exists() and all((candidate / f).exists() for f in REQUIRED_FILES):
            return candidate

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Downloading Zippto dataset from {DATASET_URL} ...")
    with urllib.request.urlopen(DATASET_URL, timeout=60) as resp:
        data = resp.read()
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        for member in zf.namelist():
            name = os.path.basename(member)
            if name in REQUIRED_FILES or name in ("questions.md", "README.md"):
                with zf.open(member) as src, open(RAW_DIR / name, "wb") as dst:
                    dst.write(src.read())
    return RAW_DIR


def welch_test(c: np.ndarray, t: np.ndarray, label: str) -> Dict[str, Any]:
    diff = float(t.mean() - c.mean())
    se = float(np.sqrt(c.var(ddof=1) / len(c) + t.var(ddof=1) / len(t)))
    tstat, pval = stats.ttest_ind(t, c, equal_var=False)
    rel_pct = float(diff / c.mean() * 100.0) if c.mean() != 0 else None
    return {
        "metric": label,
        "control_mean": round(float(c.mean()), 6),
        "treatment_mean": round(float(t.mean()), 6),
        "abs_diff": round(diff, 6),
        "rel_lift_pct": round(rel_pct, 2) if rel_pct is not None else None,
        "se": round(se, 6),
        "ci_low": round(diff - 1.96 * se, 6),
        "ci_high": round(diff + 1.96 * se, 6),
        "t_stat": round(float(tstat), 4),
        "p_value": float(pval),
        "significant_95": bool(pval < 0.05),
    }


def bootstrap_diff_ci(c: np.ndarray, t: np.ndarray, n_boot: int = 2000, seed: int = 42) -> Dict[str, float]:
    """Non-parametric bootstrap CI (robust for skewed order counts & GMV)."""
    rng = np.random.default_rng(seed)
    c_means = np.empty(n_boot)
    t_means = np.empty(n_boot)
    nc, nt = len(c), len(t)
    for i in range(n_boot):
        c_means[i] = c[rng.integers(0, nc, nc)].mean()
        t_means[i] = t[rng.integers(0, nt, nt)].mean()
    diffs = t_means - c_means
    return {
        "boot_ci_low": round(float(np.percentile(diffs, 2.5)), 6),
        "boot_ci_high": round(float(np.percentile(diffs, 97.5)), 6),
    }


def run_pipeline(raw_dir_override: Optional[Path] = None) -> Dict[str, Any]:
    raw_dir = resolve_raw_dir(raw_dir_override)
    MART_DIR.mkdir(parents=True, exist_ok=True)
    db_path = MART_DIR / "zippto.duckdb"
    if db_path.exists():
        db_path.unlink()

    print(f"Using raw data from: {raw_dir}")
    con = duckdb.connect(str(db_path))

    # Load raw tables (keep created_at as VARCHAR so raw 'Z' UTC strings are preserved for audit!)
    con.execute(f"CREATE TABLE raw_orders AS SELECT * FROM read_csv_auto('{raw_dir.as_posix()}/orders.csv', sample_size=-1, types={{'created_at': 'VARCHAR'}});")
    con.execute(f"CREATE TABLE raw_customers AS SELECT * FROM read_csv_auto('{raw_dir.as_posix()}/customers.csv');")
    con.execute(f"CREATE TABLE raw_stores AS SELECT * FROM read_csv_auto('{raw_dir.as_posix()}/stores.csv');")
    con.execute(f"CREATE TABLE raw_riders AS SELECT * FROM read_csv_auto('{raw_dir.as_posix()}/riders.csv');")
    con.execute(f"CREATE TABLE raw_experiment AS SELECT * FROM read_csv_auto('{raw_dir.as_posix()}/experiment_assignment.csv');")
    con.execute(f"CREATE TABLE raw_cost_rider AS SELECT * FROM read_csv_auto('{raw_dir.as_posix()}/cost_rider_by_hour.csv');")

    with open(raw_dir / "cost_sheet.json", "r", encoding="utf-8") as f:
        cost_sheet = json.load(f)

    # Execute SQL cleaning pipeline & experiment mart
    for sql_file in ("01_clean_pipeline.sql", "04_experiment_readout.sql"):
        sql_text = (SQL_DIR / sql_file).read_text(encoding="utf-8")
        # Only run DDL statements in 04_experiment_readout.sql (skip pure SELECTs)
        if sql_file == "04_experiment_readout.sql":
            first_stmt = sql_text.split(";")[0] + ";"
            con.execute(first_stmt)
        else:
            con.execute(sql_text)

    # Export compact Parquet marts (post-launch full detail + lightweight summaries)
    con.execute(f"COPY (SELECT * FROM fact_delivered_orders WHERE since_launch) TO '{(MART_DIR / 'orders_post_launch.parquet').as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD);")
    con.execute(f"COPY (SELECT * FROM fact_delivered_orders) TO '{(MART_DIR / 'orders_all_16w.parquet').as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD);")
    con.execute(f"COPY (SELECT * FROM store_night_spine) TO '{(MART_DIR / 'store_night_spine.parquet').as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD);")
    con.execute(f"COPY (SELECT * FROM exp_user_mart) TO '{(MART_DIR / 'exp_user_mart.parquet').as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD);")
    con.execute(f"COPY (SELECT * FROM raw_stores) TO '{(MART_DIR / 'stores.parquet').as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD);")

    # Hour alignment audit table (for M1 visual proof: raw UTC vs IST converted vs App)
    hour_audit = con.execute("""
        WITH non_test AS (
            SELECT
                source_system,
                hour_raw,
                EXTRACT(HOUR FROM created_at_ist)::INT AS hour_ist
            FROM clean_orders_all_statuses
            WHERE status = 'DELIVERED'
        ),
        raw_dist AS (
            SELECT source_system, hour_raw AS hour, COUNT(*) AS raw_cnt
            FROM non_test GROUP BY 1, 2
        ),
        ist_dist AS (
            SELECT source_system, hour_ist AS hour, COUNT(*) AS ist_cnt
            FROM non_test GROUP BY 1, 2
        )
        SELECT
            COALESCE(r.source_system, i.source_system) AS source_system,
            COALESCE(r.hour, i.hour) AS hour,
            COALESCE(r.raw_cnt, 0) AS raw_cnt,
            COALESCE(i.ist_cnt, 0) AS ist_cnt
        FROM raw_dist r
        FULL OUTER JOIN ist_dist i
            ON r.source_system = i.source_system AND r.hour = i.hour
        ORDER BY 1, 2
    """).df()
    hour_audit.to_parquet(MART_DIR / "hour_audit.parquet", index=False)

    # Trap Toggle audit data (compare Clean vs naive traps on key post-launch KPIs)
    trap_stats = con.execute("""
        SELECT
            -- Raw (uncleaned, test included, dups included, naive hour, unlinked refunds)
            (SELECT COUNT(*) FROM stg_orders WHERE status = 'DELIVERED') AS raw_delivered_rows,
            (SELECT COUNT(*) FROM stg_orders) AS total_raw_rows,
            -- Identify UTC rows directly from raw timestamp markers AND reconcile with legacy_pos
            (SELECT COUNT(*) FROM raw_orders WHERE regexp_matches(TRIM(created_at), '(Z|\\+00:00|UTC|GMT)$')) AS raw_utc_rows,
            (SELECT COUNT(*) FROM raw_orders WHERE source_system = 'legacy_pos') AS raw_legacy_pos_rows,
            (SELECT COUNT(*) FROM raw_orders WHERE regexp_matches(TRIM(created_at), '(Z|\\+00:00|UTC|GMT)$') != (source_system = 'legacy_pos')) AS utc_vs_legacy_discrepancy,
            (SELECT COUNT(*) FROM stg_orders WHERE city != city_raw) AS raw_city_dirty_rows,
            (SELECT COUNT(*) FROM stg_orders WHERE is_test) AS raw_test_rows,
            (SELECT COUNT(DISTINCT order_id) FROM stg_orders WHERE is_test) AS unique_test_orders,
            (SELECT COUNT(*) FROM stg_orders) - (SELECT COUNT(DISTINCT order_id) FROM stg_orders) AS total_raw_dup_rows,
            (SELECT COUNT(*) FROM stg_orders WHERE NOT is_test) - (SELECT COUNT(DISTINCT order_id) FROM stg_orders WHERE NOT is_test) AS non_test_dup_rows,
            (SELECT COUNT(*) FROM stg_orders WHERE is_test) - (SELECT COUNT(DISTINCT order_id) FROM stg_orders WHERE is_test) AS test_dup_rows,
            (SELECT COUNT(*) FROM clean_orders_all_statuses WHERE status = 'DELIVERED') AS clean_delivered_16w,
            (SELECT COUNT(*) FROM clean_orders_all_statuses WHERE status = 'REFUNDED') AS clean_refund_rows,
            (SELECT COUNT(*) FROM clean_orders_all_statuses WHERE status = 'CANCELLED') AS clean_cancelled_rows
    """).df().iloc[0].to_dict()

    # Store-night fixed-cost reconciliation (includes zero-order store-nights in total cost
    # WITHOUT incorrectly requiring every rupee to be allocated onto an order row).
    spine_check = con.execute("""
        SELECT
            (SELECT COUNT(*) FROM store_night_spine) AS total_store_nights,
            (SELECT SUM(CASE WHEN sn_orders = 0 THEN 1 ELSE 0 END) FROM store_night_spine) AS zero_order_store_nights,
            (SELECT ROUND(SUM(fixed_store_night_cost), 2) FROM store_night_spine) AS spine_fixed_cost,
            (SELECT ROUND(SUM(CASE WHEN sn_orders > 0 THEN fixed_store_night_cost ELSE 0.0 END), 2) FROM store_night_spine) AS active_store_night_fixed_cost,
            (SELECT ROUND(SUM(CASE WHEN sn_orders = 0 THEN fixed_store_night_cost ELSE 0.0 END), 2) FROM store_night_spine) AS zero_order_fixed_cost,
            (SELECT ROUND(SUM(allocated_store_cost), 2) FROM fact_delivered_orders WHERE since_launch) AS allocated_fixed_cost
    """).df().iloc[0].to_dict()
    assert abs(float(spine_check["allocated_fixed_cost"]) - float(spine_check["active_store_night_fixed_cost"])) < 0.01, (
        f"Active store-night allocation mismatch! active={spine_check['active_store_night_fixed_cost']} vs allocated={spine_check['allocated_fixed_cost']}"
    )
    assert abs(
        float(spine_check["active_store_night_fixed_cost"])
        + float(spine_check["zero_order_fixed_cost"])
        - float(spine_check["spine_fixed_cost"])
    ) < 0.01, (
        f"Total spine cost mismatch! active+zero={spine_check['active_store_night_fixed_cost'] + spine_check['zero_order_fixed_cost']} vs spine={spine_check['spine_fixed_cost']}"
    )
    assert int(trap_stats["utc_vs_legacy_discrepancy"]) == 0, (
        f"UTC marker vs legacy_pos mismatch: {trap_stats['utc_vs_legacy_discrepancy']}"
    )

    # Exact row duplicate count across all 15 raw columns
    exact_dup_rows = int(con.execute("""
        SELECT (SELECT COUNT(*) FROM raw_orders) - (SELECT COUNT(*) FROM (SELECT DISTINCT * FROM raw_orders))
    """).fetchone()[0])
    trap_stats["exact_row_dups"] = exact_dup_rows
    trap_stats["cross_system_or_spelling_dups"] = int(trap_stats["total_raw_dup_rows"] - exact_dup_rows)

    # Misclassification counts if UTC not converted
    tz_misclass = con.execute("""
        SELECT
            SUM(CASE WHEN (hour_raw BETWEEN 0 AND 3) != is_night THEN 1 ELSE 0 END) AS night_day_flipped,
            SUM(CASE WHEN NOT (hour_raw BETWEEN 0 AND 3) AND is_night THEN 1 ELSE 0 END) AS night_missed_as_day,
            SUM(CASE WHEN (hour_raw BETWEEN 0 AND 3) AND NOT is_night THEN 1 ELSE 0 END) AS day_false_night
        FROM fact_delivered_orders
        WHERE since_launch
    """).df().iloc[0].to_dict()
    launch_flip = int(con.execute("""
        SELECT COUNT(*)
        FROM fact_delivered_orders
        WHERE since_launch AND is_utc
          AND (created_at_ist - INTERVAL '330' MINUTE) < TIMESTAMP '2026-09-28 00:00:00'
    """).fetchone()[0])
    tz_misclass["launch_boundary_flipped"] = launch_flip

    # Refund +6h lag misclassification
    ref_misclass = con.execute("""
        WITH r AS (
            SELECT
                REGEXP_REPLACE(order_id, '-R$', '') AS parent_id,
                created_at_ist AS ref_ts,
                EXTRACT(HOUR FROM created_at_ist) BETWEEN 0 AND 3 AS ref_is_night,
                created_at_ist >= TIMESTAMP '2026-09-28 00:00:00' AS ref_post_launch
            FROM clean_orders_all_statuses
            WHERE status = 'REFUNDED'
        )
        SELECT
            COUNT(*) AS matched_refunds,
            SUM(CASE WHEN r.ref_is_night != f.is_night THEN 1 ELSE 0 END) AS refund_daypart_flipped,
            SUM(CASE WHEN r.ref_post_launch != f.since_launch THEN 1 ELSE 0 END) AS refund_launch_flipped,
            ROUND(AVG(DATEDIFF('minute', f.created_at_ist, r.ref_ts) / 60.0), 2) AS avg_lag_hours
        FROM r
        JOIN fact_delivered_orders f ON r.parent_id = f.order_id
    """).df().iloc[0].to_dict()

    # Exact Q1-Q12 answers directly from DuckDB
    q1 = int(con.execute("SELECT COUNT(*) FROM fact_delivered_orders").fetchone()[0])
    q2_df = con.execute("""
        SELECT
            RANK() OVER (ORDER BY SUM(net_gmv) DESC)::INT AS rank,
            city,
            COUNT(*)::INT AS orders,
            ROUND(SUM(gmv), 2) AS gross_gmv,
            ROUND(SUM(refund_abs), 2) AS refunds,
            ROUND(SUM(net_gmv), 2) AS net_gmv
        FROM fact_delivered_orders WHERE since_launch
        GROUP BY city ORDER BY net_gmv DESC
    """).df()
    q3 = con.execute("""
        SELECT
            SUM(CASE WHEN is_night THEN 1 ELSE 0 END)::INT AS night_orders,
            COUNT(*)::INT AS total_orders,
            ROUND(SUM(CASE WHEN is_night THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 4) AS night_share_pct
        FROM fact_delivered_orders WHERE since_launch
    """).df().iloc[0].to_dict()
    q4_df = con.execute("""
        SELECT daypart, COUNT(*)::INT AS orders, ROUND(AVG(gmv), 2) AS aov, ROUND(MEDIAN(gmv), 2) AS median_aov
        FROM fact_delivered_orders WHERE since_launch GROUP BY daypart ORDER BY daypart
    """).df()
    q5_df = con.execute("""
        SELECT daypart, SUM(CASE WHEN on_time THEN 1 ELSE 0 END)::INT AS on_time_orders,
               COUNT(*)::INT AS orders, ROUND(AVG(CASE WHEN on_time THEN 100.0 ELSE 0.0 END), 4) AS on_time_pct
        FROM fact_delivered_orders WHERE since_launch GROUP BY daypart ORDER BY daypart
    """).df()
    q6_df = con.execute("""
        WITH spine_total AS (
            SELECT SUM(fixed_store_night_cost) AS total_night_store_cost
            FROM store_night_spine
        )
        SELECT
            f.daypart,
            COUNT(*)::INT AS orders,
            ROUND(AVG(f.gmv), 2) AS avg_gmv,
            ROUND(AVG(f.discount), 2) AS avg_discount,
            ROUND(AVG(f.delivery_fee), 2) AS avg_delivery_fee,
            ROUND(AVG(f.net_revenue), 2) AS avg_net_revenue,
            ROUND(AVG(f.rider_cost_per_order), 2) AS avg_rider_cost,
            ROUND(AVG(f.packaging_cost), 2) AS avg_packaging_cost,
            ROUND(CASE WHEN f.daypart = 'Night' THEN MAX(s.total_night_store_cost) / COUNT(*) ELSE 0.0 END, 2) AS avg_store_cost,
            ROUND(AVG(f.cm_before_store), 2) AS var_cm_per_order,
            ROUND(
                (SUM(f.net_revenue) - SUM(f.rider_cost_per_order) - SUM(f.packaging_cost)
                 - CASE WHEN f.daypart = 'Night' THEN MAX(s.total_night_store_cost) ELSE 0.0 END) / COUNT(*),
            2) AS cm_per_order,
            ROUND(
                SUM(f.net_revenue) - SUM(f.rider_cost_per_order) - SUM(f.packaging_cost)
                - CASE WHEN f.daypart = 'Night' THEN MAX(s.total_night_store_cost) ELSE 0.0 END,
            2) AS total_cm,
            ROUND(
                (SUM(f.cm_before_store - 0.22 * f.refund_abs)
                 - CASE WHEN f.daypart = 'Night' THEN MAX(s.total_night_store_cost) ELSE 0.0 END) / COUNT(*),
            2) AS cm_per_order_ref_gm_adj,
            ROUND(
                (SUM(f.cm_before_store - f.refund_abs)
                 - CASE WHEN f.daypart = 'Night' THEN MAX(s.total_night_store_cost) ELSE 0.0 END) / COUNT(*),
            2) AS cm_per_order_full_ref_loss
        FROM fact_delivered_orders f
        CROSS JOIN spine_total s
        WHERE f.since_launch
        GROUP BY f.daypart
        ORDER BY f.daypart
    """).df()
    q7_df = con.execute("""
        WITH city_spine AS (
            SELECT city, SUM(fixed_store_night_cost) AS city_fixed_cost, COUNT(*)::INT AS city_store_nights
            FROM store_night_spine
            GROUP BY city
        )
        SELECT
            f.city,
            COUNT(*)::INT AS night_orders,
            ROUND(COUNT(*) * 1.0 / MAX(cs.city_store_nights), 2) AS orders_per_store_night,
            ROUND(AVG(f.gmv), 2) AS avg_gmv,
            ROUND(AVG(f.net_revenue), 2) AS avg_net_revenue,
            ROUND(AVG(f.cm_before_store), 2) AS var_cm_per_order,
            ROUND(MAX(cs.city_fixed_cost) / COUNT(*), 2) AS avg_store_cost,
            ROUND((SUM(f.net_revenue) - SUM(f.rider_cost_per_order) - SUM(f.packaging_cost) - MAX(cs.city_fixed_cost)) / COUNT(*), 2) AS cm_per_order,
            ROUND(SUM(f.net_revenue) - SUM(f.rider_cost_per_order) - SUM(f.packaging_cost) - MAX(cs.city_fixed_cost), 2) AS total_night_cm,
            ROUND(AVG(CASE WHEN f.on_time THEN 100.0 ELSE 0.0 END), 2) AS on_time_pct,
            ROUND(SUM(f.refund_abs) * 100.0 / SUM(f.gmv), 2) AS refund_rate_pct
        FROM fact_delivered_orders f
        JOIN city_spine cs ON f.city = cs.city
        WHERE f.since_launch AND f.is_night
        GROUP BY f.city
        ORDER BY cm_per_order ASC
    """).df()
    q8 = con.execute("""
        WITH cn AS (
            SELECT customer_id, COUNT(*) AS cnt
            FROM fact_delivered_orders WHERE since_launch AND is_night
            GROUP BY customer_id
        )
        SELECT
            SUM(CASE WHEN cnt >= 2 THEN 1 ELSE 0 END)::INT AS repeat_customers,
            COUNT(*)::INT AS total_night_customers,
            ROUND(SUM(CASE WHEN cnt >= 2 THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 4) AS repeat_rate_pct
        FROM cn
    """).df().iloc[0].to_dict()
    q9_df = con.execute("""
        SELECT daypart,
               ROUND(SUM(refund_abs), 2) AS refunded_gmv,
               ROUND(SUM(gmv), 2) AS gross_gmv,
               ROUND(SUM(refund_abs) * 100.0 / SUM(gmv), 4) AS refund_rate_pct,
               ROUND(AVG(CASE WHEN is_refunded THEN 100.0 ELSE 0.0 END), 4) AS order_refund_pct
        FROM fact_delivered_orders WHERE since_launch GROUP BY daypart ORDER BY daypart
    """).df()
    q12_df = con.execute("""
        WITH assigned AS (SELECT experiment_group, COUNT(*)::INT AS users FROM raw_experiment GROUP BY 1),
        no AS (SELECT experiment_group, COUNT(*)::INT AS orders FROM fact_delivered_orders WHERE since_launch AND is_night GROUP BY 1)
        SELECT a.experiment_group, a.users, n.orders, ROUND(n.orders * 1.0 / a.users, 6) AS orders_per_user
        FROM assigned a JOIN no n ON a.experiment_group = n.experiment_group ORDER BY 1
    """).df()
    c_opu = float(q12_df.loc[q12_df["experiment_group"] == "control", "orders_per_user"].iloc[0])
    t_opu = float(q12_df.loc[q12_df["experiment_group"] == "free_delivery", "orders_per_user"].iloc[0])
    q12_lift = round((t_opu - c_opu) / c_opu * 100.0, 4)

    # Experiment statistical readout
    u = con.execute("SELECT * FROM exp_user_mart").df()
    c_u = u[u["experiment_group"] == "control"]
    t_u = u[u["experiment_group"] == "free_delivery"]
    chi2_srm, p_srm = stats.chisquare([len(c_u), len(t_u)])

    exp_tests = [
        welch_test(c_u["pre_orders"].values, t_u["pre_orders"].values, "Pre-launch Orders/User (Placebo)"),
        welch_test(c_u["pre_gmv"].values, t_u["pre_gmv"].values, "Pre-launch GMV/User (Placebo)"),
        welch_test(c_u["night_converted"].values, t_u["night_converted"].values, "Night Conversion Rate (ITT)"),
        welch_test(c_u["night_orders"].values, t_u["night_orders"].values, "Night Orders/User (ITT)"),
        welch_test(c_u["night_repeat"].values, t_u["night_repeat"].values, "Night Repeat >=2/User (ITT)"),
        welch_test(c_u["night_gmv"].values, t_u["night_gmv"].values, "Night GMV/User (ITT)"),
        welch_test(c_u["night_cm_var"].values, t_u["night_cm_var"].values, "Night Var CM/User (excl. store)"),
        welch_test(c_u["night_cm_full"].values, t_u["night_cm_full"].values, "Night Full CM/User (incl. store)"),
        welch_test(c_u["day_orders"].values, t_u["day_orders"].values, "Day Orders/User (Spillover)"),
        welch_test(c_u["day_cm"].values, t_u["day_cm"].values, "Day CM/User (Spillover)"),
        welch_test(c_u["total_post_orders"].values, t_u["total_post_orders"].values, "Total Orders/User (Day+Night)"),
        welch_test(c_u["total_post_cm_var"].values, t_u["total_post_cm_var"].values, "Total Var CM/User (Day+Night)"),
        welch_test(c_u["total_post_cm_full"].values, t_u["total_post_cm_full"].values, "Total Full CM/User (Day+Night)"),
    ]
    # Add bootstrap CI for primary KPI (night_orders/user) and total_post_cm_var
    exp_tests[3].update(bootstrap_diff_ci(c_u["night_orders"].values, t_u["night_orders"].values))
    exp_tests[6].update(bootstrap_diff_ci(c_u["night_cm_var"].values, t_u["night_cm_var"].values))

    # Order-level / Buyer-level conditional tests
    buyers_c = c_u[c_u["night_orders"] >= 1]
    buyers_t = t_u[t_u["night_orders"] >= 1]
    pn = con.execute("SELECT * FROM fact_delivered_orders WHERE since_launch AND is_night").df()
    pn_c = pn[pn["experiment_group"] == "control"]
    pn_t = pn[pn["experiment_group"] == "free_delivery"]

    cond_tests = [
        welch_test(buyers_c["night_orders"].values, buyers_t["night_orders"].values, "Frequency (Orders/Night Buyer)"),
        welch_test(buyers_c["night_repeat"].values, buyers_t["night_repeat"].values, "Repeat % (Among Night Buyers)"),
        welch_test(pn_c["gmv"].values, pn_t["gmv"].values, "Night AOV (GMV/Order)"),
        welch_test(pn_c["cm_before_store"].values, pn_t["cm_before_store"].values, "Night Var CM/Order"),
        welch_test(pn_c["cm_order"].values, pn_t["cm_order"].values, "Night Full CM/Order"),
        welch_test(pn_c["on_time"].astype(float).values, pn_t["on_time"].astype(float).values, "Night On-Time %"),
    ]

    # CUPED honest check
    corr_cuped = float(np.corrcoef(u["night_orders"], u["pre_orders"])[0, 1])
    theta = float(np.cov(u["night_orders"], u["pre_orders"])[0, 1] / np.var(u["pre_orders"]))
    cuped_vr = float(1.0 - np.var(u["night_orders"] - theta * (u["pre_orders"] - u["pre_orders"].mean())) / np.var(u["night_orders"]))

    # Weekly novelty decay
    n_c, n_t = len(c_u), len(t_u)
    wk = pn.groupby(["week_num", "week_start", "experiment_group"]).size().unstack(fill_value=0).reset_index()
    wk["week_start"] = wk["week_start"].astype(str)
    wk["ctrl_opu"] = wk["control"] / n_c
    wk["free_opu"] = wk["free_delivery"] / n_t
    wk["lift_pct"] = (wk["free_opu"] - wk["ctrl_opu"]) / wk["ctrl_opu"] * 100.0
    wk["diff_opu"] = wk["free_opu"] - wk["ctrl_opu"]
    # Per-week CI on diff_opu (normal approx of Poisson/Welch)
    slope, intercept, r_val, p_slope, se_slope = stats.linregress(wk["week_num"], wk["lift_pct"])

    # Counterfactual 100% Control (Rs 25 fee) city projection
    ctrl_share = n_c / (n_c + n_t)
    counterfactual = []
    for city in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
        cc = pn[(pn["city"] == city) & (pn["experiment_group"] == "control")]
        scaled_orders = len(cc) / ctrl_share
        opsn = scaled_orders / (4 * 56)
        var_cm = float(cc["cm_before_store"].mean())
        store_po = 2300.0 / opsn
        cm_po = var_cm - store_po
        counterfactual.append({
            "city": city,
            "ctrl_orders_actual": int(len(cc)),
            "scaled_orders_8w": round(scaled_orders),
            "orders_per_store_night": round(opsn, 2),
            "var_cm_per_order": round(var_cm, 2),
            "store_cost_per_order": round(store_po, 2),
            "cm_per_order_4stores": round(cm_po, 2),
            "total_cm_8w_4stores": round(cm_po * scaled_orders, 2),
            "breakeven_opsn": round(2300.0 / var_cm, 1),
        })

    # City-level experiment balance check
    city_srm = []
    for city in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
        uc = u[u["city"] == city]
        cc_n = int((uc["experiment_group"] == "control").sum())
        tt_n = int((uc["experiment_group"] == "free_delivery").sum())
        _, p_c = stats.chisquare([cc_n, tt_n])
        c_m = float(uc[uc["experiment_group"] == "control"]["night_orders"].mean())
        t_m = float(uc[uc["experiment_group"] == "free_delivery"]["night_orders"].mean())
        _, p_lift = stats.ttest_ind(
            uc[uc["experiment_group"] == "free_delivery"]["night_orders"],
            uc[uc["experiment_group"] == "control"]["night_orders"],
            equal_var=False,
        )
        city_srm.append({
            "city": city, "control_users": cc_n, "free_users": tt_n,
            "srm_p": round(float(p_c), 4),
            "ctrl_opu": round(c_m, 4), "free_opu": round(t_m, 4),
            "lift_pct": round((t_m - c_m) / c_m * 100.0, 2),
            "lift_p": float(p_lift),
        })

    # Raw trap snapshot (for dashboard "Trap Toggle" summary)
    raw_city_map = con.execute("""
        SELECT city_raw, city, COUNT(*)::INT AS rows
        FROM stg_orders
        GROUP BY 1, 2
        ORDER BY 2, 3 DESC
    """).df()
    raw_city_map.to_parquet(MART_DIR / "city_spelling_audit.parquet", index=False)

    # Cohort retention matrix
    first_wk = pn.groupby("customer_id")["week_num"].min().rename("cohort_wk")
    pn_coh = pn.merge(first_wk, on="customer_id")
    pn_coh["wk_offset"] = pn_coh["week_num"] - pn_coh["cohort_wk"]
    cohort_all = pn_coh.groupby(["cohort_wk", "wk_offset"])["customer_id"].nunique().reset_index()
    cohort_all.to_parquet(MART_DIR / "cohort_retention.parquet", index=False)

    # Store-level summary
    store_summary = con.execute("""
        SELECT
            city, store_id, COUNT(*)::INT AS night_orders,
            ROUND(COUNT(*) / 56.0, 2) AS orders_per_night,
            ROUND(AVG(gmv), 2) AS avg_gmv,
            ROUND(AVG(cm_before_store), 2) AS var_cm_per_order,
            ROUND(AVG(allocated_store_cost), 2) AS avg_store_cost,
            ROUND(AVG(cm_order), 2) AS cm_per_order,
            ROUND(SUM(cm_order), 2) AS total_cm,
            ROUND(AVG(CASE WHEN on_time THEN 100.0 ELSE 0.0 END), 2) AS on_time_pct,
            ROUND(SUM(refund_abs) * 100.0 / SUM(gmv), 2) AS refund_rate_pct
        FROM fact_delivered_orders WHERE since_launch AND is_night
        GROUP BY city, store_id ORDER BY cm_per_order ASC
    """).df()
    store_summary.to_parquet(MART_DIR / "store_summary.parquet", index=False)

    # Exact night order/user relative CI bounds & policy swing numbers
    q12_rel_ci_low = round(exp_tests[3]["ci_low"] / exp_tests[3]["control_mean"] * 100.0, 2)
    q12_rel_ci_high = round(exp_tests[3]["ci_high"] / exp_tests[3]["control_mean"] * 100.0, 2)
    mult_yr = 52.0 / 8.0
    sq_8w = float(q6_df.loc[q6_df["daypart"] == "Night", "total_cm"].iloc[0])
    sq_yr = sq_8w * mult_yr
    cf_map = {r["city"]: r for r in counterfactual}
    step1_yr = sum(r["total_cm_8w_4stores"] for r in counterfactual) * mult_yr
    gain_end_free_yr = step1_yr - sq_yr
    gain_pause_gh_yr = -(cf_map["Gurugram"]["total_cm_8w_4stores"] + cf_map["Hyderabad"]["total_cm_8w_4stores"]) * mult_yr
    bm_avg_disc = float(pn[(pn["experiment_group"] == "control") & (pn["city"].isin(["Bengaluru", "Mumbai"]))]["discount"].mean())
    scaled_bm = cf_map["Bengaluru"]["scaled_orders_8w"] + cf_map["Mumbai"]["scaled_orders_8w"]
    gain_cut_promo_yr = (scaled_bm * 0.22 * bm_avg_disc * 0.90) * mult_yr
    gain_mum_3st_yr = (2300.0 * 56.0 - 0.05 * cf_map["Mumbai"]["scaled_orders_8w"] * cf_map["Mumbai"]["var_cm_per_order"]) * mult_yr
    target_yr = sq_yr + gain_end_free_yr + gain_pause_gh_yr + gain_cut_promo_yr + gain_mum_3st_yr
    policy_bridge = {
        "status_quo_8w": round(sq_8w, 2),
        "status_quo_yr_lakhs": round(sq_yr / 1e5, 2),
        "gain_end_free_yr_lakhs": round(gain_end_free_yr / 1e5, 2),
        "gain_pause_hyd_gur_yr_lakhs": round(gain_pause_gh_yr / 1e5, 2),
        "gain_cut_night15_yr_lakhs": round(gain_cut_promo_yr / 1e5, 2),
        "gain_mum_4to3_yr_lakhs": round(gain_mum_3st_yr / 1e5, 2),
        "target_run_rate_yr_lakhs": round(target_yr / 1e5, 2),
        "total_swing_yr_lakhs": round((target_yr - sq_yr) / 1e5, 2),
    }

    summary = {
        "cost_sheet": cost_sheet,
        "audit": {**{k: (int(v) if isinstance(v, (np.integer, int)) else float(v)) for k, v in trap_stats.items()},
                  "store_night_reconciliation": {k: (int(v) if k in ("total_store_nights", "zero_order_store_nights") else float(v)) for k, v in spine_check.items()},
                  "tz_misclass": {k: int(v) for k, v in tz_misclass.items()},
                  "refund_misclass": {k: (int(v) if k != "avg_lag_hours" else float(v)) for k, v in ref_misclass.items()}},
        "questions": {
            "q1_delivered_16w": q1,
            "q2_net_gmv_by_city": q2_df.to_dict(orient="records"),
            "q3_night_share": q3,
            "q4_aov": q4_df.to_dict(orient="records"),
            "q5_on_time": q5_df.to_dict(orient="records"),
            "q6_cm_per_order": q6_df.to_dict(orient="records"),
            "q7_night_by_city": q7_df.to_dict(orient="records"),
            "q8_night_repeat": q8,
            "q9_refund_rate": q9_df.to_dict(orient="records"),
            "q10_duplicates_removed": {
                "total_raw": int(trap_stats["total_raw_dup_rows"]),
                "non_test": int(trap_stats["non_test_dup_rows"]),
                "test": int(trap_stats["test_dup_rows"]),
                "exact_row_only": int(trap_stats["exact_row_dups"]),
            },
            "q11_raw_utc_rows": int(trap_stats["raw_utc_rows"]),
            "q12_experiment": {
                "groups": q12_df.to_dict(orient="records"),
                "lift_pct": q12_lift,
                "abs_diff": round(t_opu - c_opu, 6),
                "rel_ci_low_pct": q12_rel_ci_low,
                "rel_ci_high_pct": q12_rel_ci_high,
            },
        },
        "experiment": {
            "srm": {
                "control_users": n_c, "free_users": n_t,
                "total_users": n_c + n_t,
                "free_share_pct": round(n_t / (n_c + n_t) * 100.0, 3),
                "chi2": round(float(chi2_srm), 4), "p_value": round(float(p_srm), 4),
            },
            "itt_tests": exp_tests,
            "conditional_tests": cond_tests,
            "cuped_check": {
                "corr_pre_vs_night_orders": round(corr_cuped, 4),
                "theta": round(theta, 4),
                "variance_reduction_pct": round(cuped_vr * 100.0, 2),
            },
            "weekly_novelty": wk.to_dict(orient="records"),
            "novelty_regression": {
                "slope_pp_per_week": round(float(slope), 3),
                "intercept": round(float(intercept), 3),
                "r_squared": round(float(r_val ** 2), 3),
                "p_value": float(p_slope),
                "std_err": round(float(se_slope), 3),
            },
            "city_srm_and_lift": city_srm,
        },
        "counterfactual_100pct_control": counterfactual,
        "policy_bridge": policy_bridge,
    }

    with open(MART_DIR / "results_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    con.close()
    print("\n✅ Pipeline complete! Marts written to:", MART_DIR)
    for p in sorted(MART_DIR.glob("*")):
        print(f"  - {p.name:32s} ({p.stat().st_size / 1024:.1f} KB)")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run Zippto Night Owl DuckDB ETL pipeline.")
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=None,
        help="Optional directory containing raw Zippto CSV/JSON files (or set ZIPPTO_RAW_DIR).",
    )
    args = parser.parse_args()
    run_pipeline(raw_dir_override=args.raw_dir)
