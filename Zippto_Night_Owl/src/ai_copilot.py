"""
Zippto Night Owl — Gen AI SQL Copilot & Automated Trap Guardrail (M7)
---------------------------------------------------------------------
Demonstrates practical Gen AI engineering for analytics:
1. Natural-language -> DuckDB SQL (live LLM via OpenAI API key if provided,
   OR deterministic Verified Local SQL Engine with zero API key needed).
2. Strict read-only SQL Guardrail Verifier that:
   - Blocks non-SELECT/WITH queries, multiple statements, mutating/DDL keywords,
     and DuckDB file/network reader functions.
   - Audits queries against Zippto's known data traps (UTC/IST mix, missing
     ₹2,300/store-night fixed cost, uncleaned raw_orders table).
   - Blocks execution completely whenever ANY guardrail check returns FAIL.
3. Sandboxed in-memory DuckDB execution with `enable_external_access = false`
   applied after loading only the approved analytical views.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, Any, List, Tuple, Optional

import duckdb
import pandas as pd

MART_DIR = Path(__file__).resolve().parent.parent / "data" / "mart"

# Mutating, DDL, config, and external I/O keywords/functions blocked strictly
FORBIDDEN_KEYWORDS = (
    "insert", "update", "delete", "drop", "alter", "create", "replace",
    "truncate", "merge", "copy", "attach", "detach", "export", "import",
    "pragma", "set", "reset", "load", "install", "call", "vacuum",
    "checkpoint", "use", "grant", "revoke", "begin", "commit", "rollback",
    "execute", "prepare", "deallocate",
)

FORBIDDEN_IO_FUNCS = (
    "read_csv", "read_csv_auto", "read_parquet", "read_json", "read_json_auto",
    "read_text", "read_blob", "parquet_scan", "csv_scan", "glob",
    "httpfs", "sqlite_scan", "postgres_scan", "mysql_scan",
)

SAMPLE_PROMPTS = [
    "Which city burns the most money per night order?",
    "Compare night contribution margin for free_delivery vs control by city",
    "Show weekly novelty decay of free delivery night orders",
    "What is the night repeat rate and top-line impact of NIGHT15 promo?",
    "Which individual night-enabled stores are already profitable?",
    "How does refund rate compare between on-time and late deliveries?",
    "Show contribution margin by hour band since launch",
    "Demonstrate a BAD AI query that forgets UTC/IST and store fixed costs (simulated)",
]

# Verified local templates (work offline without any API key)
LOCAL_TEMPLATES: List[Tuple[List[str], str, str, str]] = [
    (
        ["bad ai", "wrong", "trap", "mistake", "naive", "forget", "simulated"],
        "Simulated Naive AI Query (Intentionally Flawed — Guardrail Demo)",
        """-- SIMULATED NAIVE LLM OUTPUT (demonstrates M7 guardrail blocking):
SELECT
    city,
    COUNT(*) AS orders,
    ROUND(AVG(0.22 * (gmv - discount) + delivery_fee - rider_cost_per_order - 7), 2) AS fake_cm_per_order
FROM orders_post_launch
WHERE hour_raw BETWEEN 0 AND 3
GROUP BY city
ORDER BY fake_cm_per_order ASC;""",
        "Simulated flaw demo: uses raw UTC-mixed `hour_raw` (misclassifying 12,071 post-launch orders between Day and Night) and omits the ₹2,300/store-night fixed cost (`allocated_store_cost`), which falsely reports +₹55.52/order average variable margin instead of the true −₹21.52/order full contribution margin. The guardrail returns FAIL and blocks execution.",
    ),
    (
        ["burn", "worst", "most negative", "lose", "city"],
        "Night Contribution Margin by City (Ranked Worst to Best)",
        """WITH city_spine AS (
    SELECT
        city,
        COUNT(*) AS city_store_nights,
        SUM(fixed_store_night_cost) AS city_fixed_cost
    FROM store_night_spine
    GROUP BY city
)
SELECT
    f.city,
    COUNT(*) AS night_orders,
    ROUND(COUNT(*) * 1.0 / MAX(cs.city_store_nights), 2) AS orders_per_store_night,
    ROUND(AVG(f.gmv), 2) AS avg_gmv,
    ROUND(AVG(f.cm_before_store), 2) AS var_cm_per_order,
    ROUND(MAX(cs.city_fixed_cost) / COUNT(*), 2) AS store_fixed_per_order,
    ROUND(
        (SUM(f.net_revenue) - SUM(f.rider_cost_per_order) - SUM(f.packaging_cost) - MAX(cs.city_fixed_cost))
        / COUNT(*),
    2) AS cm_per_order,
    ROUND(
        SUM(f.net_revenue) - SUM(f.rider_cost_per_order) - SUM(f.packaging_cost) - MAX(cs.city_fixed_cost),
    0) AS total_8w_cm_inr
FROM orders_post_launch f
JOIN city_spine cs ON f.city = cs.city
WHERE f.is_night
GROUP BY f.city
ORDER BY cm_per_order ASC;""",
        "Hyderabad (−₹52.14/order) and Gurugram (−₹50.65/order) drive 83.8% of total night losses (₹5.29L of ₹6.32L) using full city store-night fixed costs from `store_night_spine` (including any zero-order store-nights).",
    ),
    (
        ["free_delivery", "control", "experiment", "group", "subsidy"],
        "Night Unit Economics: City × Experiment Group",
        """WITH city_spine AS (
    SELECT city, SUM(fixed_store_night_cost) AS city_fixed_cost
    FROM store_night_spine
    GROUP BY city
),
city_orders AS (
    SELECT city, COUNT(*) AS city_night_orders
    FROM orders_post_launch
    WHERE is_night
    GROUP BY city
)
SELECT
    f.city,
    f.experiment_group,
    COUNT(*) AS night_orders,
    ROUND(AVG(f.delivery_fee), 2) AS avg_fee,
    ROUND(AVG(f.cm_before_store), 2) AS var_cm_per_order,
    ROUND(MAX(cs.city_fixed_cost) / MAX(co.city_night_orders), 2) AS store_cost_per_order,
    ROUND(MAX(cs.city_fixed_cost), 0) AS city_full_store_cost_inr,
    ROUND(
        AVG(f.cm_before_store) - (MAX(cs.city_fixed_cost) / MAX(co.city_night_orders)),
    2) AS cm_per_order,
    ROUND(
        SUM(f.cm_before_store) - (MAX(cs.city_fixed_cost) * COUNT(*) / MAX(co.city_night_orders)),
    0) AS total_8w_cm_inr
FROM orders_post_launch f
JOIN city_spine cs ON f.city = cs.city
JOIN city_orders co ON f.city = co.city
WHERE f.is_night
GROUP BY f.city, f.experiment_group
ORDER BY f.city, f.experiment_group;""",
        "Key insight: allocates each city's full store-night fixed cost from `store_night_spine` (incl. zero-order store-nights) across that city's night orders without double-counting across experiment groups. At ₹25 delivery fee (control), Bengaluru and Mumbai are already margin-positive.",
    ),
    (
        ["novelty", "weekly", "decay", "week", "trend"],
        "Weekly Novelty Decay (Weeks 9–16)",
        """SELECT
    week_num,
    week_start,
    SUM(CASE WHEN experiment_group = 'control' THEN 1 ELSE 0 END) AS ctrl_orders,
    SUM(CASE WHEN experiment_group = 'free_delivery' THEN 1 ELSE 0 END) AS free_orders,
    ROUND((SUM(CASE WHEN experiment_group = 'free_delivery' THEN 1 ELSE 0 END) / 21098.0
           / NULLIF(SUM(CASE WHEN experiment_group = 'control' THEN 1 ELSE 0 END) / 20902.0, 0) - 1) * 100, 2) AS lift_pct,
    ROUND(SUM(cm_order), 0) AS total_night_cm_inr
FROM orders_post_launch
WHERE is_night
GROUP BY week_num, week_start
ORDER BY week_num;""",
        "Observed novelty decay across 8 weekly data points: free delivery started at +36.57% lift in Week 9, declined at −4.26 pp/week (p = 0.0022), and reached −0.03% by Week 16. Note: n = 8 weekly points limits regression power.",
    ),
    (
        ["promo", "night15", "discount", "repeat"],
        "NIGHT15 Promo Impact on Night Margin",
        """SELECT
    promo_code,
    COUNT(*) AS night_orders,
    ROUND(AVG(gmv), 2) AS avg_gmv,
    ROUND(AVG(discount), 2) AS avg_discount,
    ROUND(AVG(cm_before_store), 2) AS var_cm_per_order,
    ROUND(AVG(cm_order), 2) AS cm_per_order,
    ROUND(SUM(cm_order), 0) AS total_cm_inr
FROM orders_post_launch
WHERE is_night
GROUP BY promo_code
ORDER BY cm_per_order ASC;""",
        "Orders using NIGHT15 (18.1% of night orders) lose −₹32.91/order vs −₹19.00 without promo — an extra −₹13.91/order drag under the 22% cost_sheet.json formula.",
    ),
    (
        ["store", "profitable", "dark store", "sben"],
        "Store-Level Night Profitability (All 16 Night-Enabled Stores)",
        """SELECT
    city,
    store_id,
    COUNT(*) AS night_orders,
    ROUND(COUNT(*) / 56.0, 2) AS orders_per_night,
    ROUND(AVG(allocated_store_cost), 2) AS store_cost_po,
    ROUND(AVG(cm_order), 2) AS cm_per_order,
    ROUND(SUM(cm_order), 0) AS total_8w_cm_inr
FROM orders_post_launch
WHERE is_night
GROUP BY city, store_id
ORDER BY cm_per_order DESC;""",
        "SBEN01 (Bengaluru, 46.2 orders/night) is already net margin-positive (+₹0.25/order) even with the 50% free-delivery subsidy drag.",
    ),
    (
        ["refund", "late", "on-time", "on_time"],
        "Refund Rate by Daypart × On-Time Status",
        """SELECT
    daypart,
    on_time,
    COUNT(*) AS orders,
    ROUND(AVG(CASE WHEN is_refunded THEN 100.0 ELSE 0.0 END), 2) AS order_refund_pct,
    ROUND(SUM(refund_abs) * 100.0 / SUM(gmv), 2) AS gmv_refund_pct
FROM orders_post_launch
GROUP BY daypart, on_time
ORDER BY daypart, on_time;""",
        "Night refund rate (2.72% of GMV vs 1.81% day) is elevated regardless of on-time delivery — pointing toward order quality/accuracy or fraud risk rather than speed.",
    ),
    (
        ["hour", "band", "time", "afternoon", "evening", "morning"],
        "Contribution Margin by Hour Band (Since Launch)",
        """SELECT
    hour_band,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS avg_gmv,
    ROUND(AVG(net_revenue), 2) AS avg_net_rev,
    ROUND(AVG(rider_cost_per_order), 2) AS avg_rider_cost,
    ROUND(AVG(allocated_store_cost), 2) AS avg_store_cost,
    ROUND(AVG(cm_order), 2) AS cm_per_order,
    ROUND(SUM(cm_order), 0) AS total_8w_cm_inr
FROM orders_post_launch
GROUP BY hour_band
ORDER BY hour_band;""",
        "Every daytime hour band is margin-positive (+₹90.02 to +₹98.88/order). Only 00-03 Night is negative (−₹21.52/order).",
    ),
]


def _strip_comments_and_strings(sql: str) -> str:
    """Remove SQL comments and single-quoted literals for safe static inspection."""
    # Remove /* ... */ block comments
    cleaned = re.sub(r"/\*.*?\*/", " ", sql, flags=re.DOTALL)
    # Remove -- ... line comments
    cleaned = re.sub(r"--[^\n]*", " ", cleaned)
    # Replace single-quoted string literals with empty quotes (handle escaped '')
    cleaned = re.sub(r"'(?:''|[^'])*'", "''", cleaned)
    return cleaned.strip()


def _normalize_statement(sql: str) -> Tuple[str, str]:
    """Return (stripped_no_trailing_semicolon, executable_sql_without_trailing_semicolon)."""
    raw_stripped = sql.strip()
    if raw_stripped.endswith(";"):
        raw_stripped = raw_stripped[:-1].strip()
    sanitized = _strip_comments_and_strings(sql)
    if sanitized.endswith(";"):
        sanitized = sanitized[:-1].strip()
    return sanitized, raw_stripped


def audit_sql_guardrails(sql: str) -> List[Dict[str, str]]:
    """
    Static analyzer checking any SQL query for strict read-only safety AND
    the known Zippto data traps (M7). Any FAIL status completely blocks execution.
    """
    sanitized, _ = _normalize_statement(sql)
    s = sanitized.lower()
    checks: List[Dict[str, str]] = []

    # Rule 1: Single read-only SELECT / WITH statement only
    if not s:
        checks.append({
            "rule": "Single SELECT/WITH Statement",
            "status": "FAIL",
            "detail": "Empty SQL statement — execution blocked.",
        })
    elif ";" in s:
        checks.append({
            "rule": "Single SELECT/WITH Statement",
            "status": "FAIL",
            "detail": "Multiple SQL statements detected (`;`) — execution blocked.",
        })
    elif not re.match(r"^(select|with)\b", s):
        checks.append({
            "rule": "Single SELECT/WITH Statement",
            "status": "FAIL",
            "detail": "Query must begin with SELECT or WITH — execution blocked.",
        })
    else:
        checks.append({
            "rule": "Single SELECT/WITH Statement",
            "status": "PASS",
            "detail": "Verified single read-only SELECT/WITH statement.",
        })

    # Rule 2: Forbidden mutating/DDL/external I/O keywords & functions
    bad_kw = [kw for kw in FORBIDDEN_KEYWORDS if re.search(rf"\b{kw}\b", s)]
    bad_io = [fn for fn in FORBIDDEN_IO_FUNCS if re.search(rf"\b{fn}\b", s)]
    if bad_kw or bad_io:
        flagged = ", ".join(sorted(set(bad_kw + bad_io)))
        checks.append({
            "rule": "Read-Only & Sandbox Safety",
            "status": "FAIL",
            "detail": f"Forbidden keyword/function detected ({flagged}) — execution blocked.",
        })
    else:
        checks.append({
            "rule": "Read-Only & Sandbox Safety",
            "status": "PASS",
            "detail": "No mutating, DDL, config, or file/network access calls detected.",
        })

    # Rule 3: Pre-cleaned mart confirmation (block raw_orders direct access)
    if re.search(r"\braw_orders\b", s) and not re.search(r"\bis_test\b", s):
        checks.append({
            "rule": "Test Orders & Dedup",
            "status": "FAIL",
            "detail": "Queries `raw_orders` directly without filtering `is_test` or deduplicating cross-system `order_id`s — execution blocked.",
        })
    else:
        checks.append({
            "rule": "Test Orders & Dedup",
            "status": "PASS",
            "detail": "Reads from deduplicated, test-filtered, `-R` refund-linked marts.",
        })

    # Rule 4: UTC / IST Timezone trap
    if re.search(r"\bhour_raw\b", s):
        checks.append({
            "rule": "Timezone (UTC→IST)",
            "status": "FAIL",
            "detail": "Uses raw UTC-mixed `hour_raw`! 12,071 post-launch delivered orders are misclassified between Day and Night — execution blocked.",
        })
    elif not any(re.search(rf"\b{col}\b", s) for col in ("created_at_ist", "is_night", "hour_band", "daypart", "hour_ist")):
        checks.append({
            "rule": "Timezone (UTC→IST)",
            "status": "WARN",
            "detail": "Query does not explicitly filter/group on IST-normalized time columns (`is_night`, `hour_band`, `daypart`, `created_at_ist`).",
        })
    else:
        checks.append({
            "rule": "Timezone (UTC→IST)",
            "status": "PASS",
            "detail": "Uses IST-normalized time dimensions (`is_night` / `daypart` / `hour_band`).",
        })

    # Rule 5: Night Store Fixed Cost spine
    mentions_cm = any(re.search(rf"\b{k}\b", s) for k in ("cm", "cm_before_store", "margin", "profit", "net_revenue")) or "0.22" in s
    if mentions_cm:
        if any(re.search(rf"\b{col}\b", s) for col in ("allocated_store_cost", "cm_order", "store_night_spine")):
            checks.append({
                "rule": "Store-Night Fixed Cost",
                "status": "PASS",
                "detail": "Includes ₹2,300/store-night fixed cost allocation (`allocated_store_cost` / `cm_order` / `store_night_spine`).",
            })
        else:
            checks.append({
                "rule": "Store-Night Fixed Cost",
                "status": "FAIL",
                "detail": "Computes margin WITHOUT ₹2,300/store-night fixed cost! Overstates night CM by ₹70.23/order — execution blocked.",
            })

    return checks


def guardrails_passed(checks: List[Dict[str, str]]) -> bool:
    """Return True only when zero checks have status == 'FAIL'."""
    return all(c["status"] != "FAIL" for c in checks)


def generate_sql(question: str, api_key: Optional[str] = None) -> Dict[str, Any]:
    """Generate SQL using OpenAI (if key provided) or Verified Local Template Engine."""
    if api_key and api_key.strip().startswith("sk-"):
        try:
            from openai import OpenAI
            client = OpenAI(api_key=api_key.strip())
            schema = """
Table: orders_post_launch (cleaned, delivered, IST-normalized orders since 2026-09-28; 173,726 rows)
Columns: order_id, customer_id, store_id, rider_id, city, source_system, is_utc, created_at_ist,
  order_date_ist, hour_ist, hour_raw (DO NOT USE - naive UTC mixed!), is_night, daypart ('Night'/'Day'),
  hour_band ('00-03 Night','06-11 Morning','12-16 Afternoon','17-21 Evening Peak','22-23 Late Eve'),
  week_num (9..16), week_start, gmv, discount, delivery_fee, promo_code ('NONE','SAVE15','NIGHT15'),
  promised_minutes, delivered_minutes, on_time (bool), refund_abs (>=0), is_refunded (bool), net_gmv,
  night_enabled (bool), experiment_group ('control'/'free_delivery'), rider_cost_per_order,
  packaging_cost (7.0), net_revenue, cm_before_store, allocated_store_cost, cm_order (full CM incl store fixed cost).
Table: store_night_spine (896 rows: 16 night-enabled stores * 56 nights; fixed_store_night_cost = 2300.0).
Total assigned users: control=20902, free_delivery=21098.
"""
            resp = client.chat.completions.create(
                model="gpt-4o-mini",
                temperature=0,
                messages=[
                    {"role": "system", "content": f"You are a senior DuckDB SQL analyst. Return ONLY a single valid read-only DuckDB SELECT or WITH query, no markdown fences, no semicolons inside.\n{schema}"},
                    {"role": "user", "content": question},
                ],
            )
            sql = resp.choices[0].message.content.strip().replace("```sql", "").replace("```", "").strip()
            return {
                "mode": "Live LLM (gpt-4o-mini)",
                "title": question,
                "sql": sql,
                "note": "Generated live via OpenAI and audited by the strict Zippto SQL Guardrail before execution.",
            }
        except Exception as exc:
            note_prefix = f"Live LLM failed ({exc}); fell back to Verified Local SQL Engine. "
    else:
        note_prefix = ""

    q_low = question.lower()
    best_match = LOCAL_TEMPLATES[1]  # default: city burn
    best_score = -1
    for keywords, title, sql, note in LOCAL_TEMPLATES:
        score = sum(1 for kw in keywords if kw in q_low)
        if score > best_score:
            best_score = score
            best_match = (keywords, title, sql, note)

    _, title, sql, note = best_match
    return {
        "mode": "Verified Local SQL Engine (No API Key Needed)",
        "title": title,
        "sql": sql,
        "note": note_prefix + note,
    }


def execute_safe_sql(sql: str) -> Tuple[Optional[pd.DataFrame], Optional[str], List[Dict[str, str]]]:
    """
    Validate SQL via audit_sql_guardrails BEFORE executing against a sandboxed
    in-memory DuckDB instance with external access disabled.
    Returns (dataframe_or_None, error_or_None, guardrail_checks).
    """
    checks = audit_sql_guardrails(sql)
    if not guardrails_passed(checks):
        failed_rules = [f"{c['rule']}: {c['detail']}" for c in checks if c["status"] == "FAIL"]
        return None, "Execution blocked by SQL Guardrail — " + " | ".join(failed_rules), checks

    post_path = MART_DIR / "orders_post_launch.parquet"
    spine_path = MART_DIR / "store_night_spine.parquet"
    if not post_path.exists() or not spine_path.exists():
        return None, "Missing analytical Parquet marts. Run `python src/etl.py` to build data/mart/.", checks

    _, exec_sql = _normalize_statement(sql)
    con = None
    try:
        con = duckdb.connect(":memory:")
        con.execute(f"CREATE TABLE orders_post_launch AS SELECT * FROM read_parquet('{post_path.as_posix()}');")
        con.execute(f"CREATE TABLE store_night_spine AS SELECT * FROM read_parquet('{spine_path.as_posix()}');")
        # Lock down DuckDB so user/AI SQL cannot read local files or network URLs
        con.execute("SET enable_external_access = false;")
        df = con.execute(exec_sql).df()
        return df, None, checks
    except Exception as exc:
        return None, str(exc), checks
    finally:
        if con is not None:
            con.close()
