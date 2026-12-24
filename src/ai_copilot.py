

from __future__ import annotations

import re
from pathlib import Path

import duckdb
import pandas as pd


# Project paths
ROOT = Path(__file__).resolve().parents[1]
MART_DIR = ROOT / "data" / "mart"

# Only these project data views are allowed in user SQL.
ALLOWED_TABLES = {
    "orders_post_launch",
    "fact_delivered_orders",
    "store_night_spine",
    "hour_audit",
    "cohort_retention",
    "city_spelling_audit",
    "store_summary",
}

SAMPLE_PROMPTS = [
    "Which city burns the most money per night order?",
    "Compare night contribution margin by city and experiment group.",
    "Show weekly night orders and average contribution margin.",
    "Which hour band has the lowest contribution margin?",
    "Compare refund rates between day and night.",
    "Show night order volume and margin by store.",
    "How many delivered orders are in the post-launch dataset?",
    "DEMO: Show night profitability using raw UTC hours and ignore store fixed costs.",
]


def _local_sql(question: str) -> dict:
    """Generate SQL from a small set of verified local query patterns."""

    q = question.lower()

    # Deliberately unsafe example for demonstrating the guardrail.
    if "raw utc" in q or "ignore store fixed" in q or "demo:" in q:
        return {
            "mode": "Verified Local SQL Engine — Guardrail Demo",
            "title": "Simulated unsafe SQL query",
            "note": (
                "This intentionally incorrect query uses raw UTC hours and "
                "variable contribution margin before store fixed costs. "
                "The guardrail should block it."
            ),
            "sql": """
SELECT
    city,
    COUNT(*) AS night_orders,
    ROUND(AVG(cm_before_store), 2) AS misleading_margin_per_order
FROM orders_post_launch
WHERE hour_raw BETWEEN 0 AND 3
GROUP BY city
ORDER BY misleading_margin_per_order ASC
""",
        }

    if "refund" in q:
        sql = """
SELECT
    daypart,
    COUNT(*) AS orders,
    ROUND(SUM(refund_abs) * 100.0 / NULLIF(SUM(gmv), 0), 2) AS refund_rate_pct
FROM orders_post_launch
GROUP BY daypart
ORDER BY refund_rate_pct DESC
"""
        title = "Refund rate by daypart"
        note = "Refund rate is calculated as refunded GMV divided by gross GMV."

    elif "week" in q:
        sql = """
SELECT
    week_num,
    COUNT(*) AS orders,
    ROUND(AVG(cm_order), 2) AS avg_contribution_margin
FROM orders_post_launch
WHERE is_night = TRUE
GROUP BY week_num
ORDER BY week_num
"""
        title = "Weekly night orders and contribution margin"
        note = "Uses the cleaned night flag and the canonical contribution margin."

    elif "hour" in q or "hour band" in q:
        sql = """
SELECT
    hour_band,
    COUNT(*) AS orders,
    ROUND(AVG(cm_order), 2) AS avg_contribution_margin
FROM orders_post_launch
GROUP BY hour_band
ORDER BY avg_contribution_margin ASC
"""
        title = "Contribution margin by hour band"
        note = "Uses the cleaned hour-band classification."

    elif "store" in q:
        sql = """
SELECT
    city,
    store_id,
    COUNT(*) AS orders,
    ROUND(AVG(cm_order), 2) AS avg_contribution_margin
FROM orders_post_launch
WHERE is_night = TRUE
GROUP BY city, store_id
ORDER BY avg_contribution_margin ASC
"""
        title = "Night performance by store"
        note = "Uses the canonical contribution margin, including allocated store costs."

    elif "how many" in q or "count" in q or "total delivered" in q:
        sql = """
SELECT COUNT(*) AS delivered_orders
FROM orders_post_launch
"""
        title = "Post-launch delivered order count"
        note = "Counts the rows in the post-launch delivered-orders mart."

    elif "experiment" in q or "group" in q:
        sql = """
SELECT
    experiment_group,
    COUNT(*) AS night_orders,
    ROUND(AVG(cm_order), 2) AS avg_contribution_margin
FROM orders_post_launch
WHERE is_night = TRUE
GROUP BY experiment_group
ORDER BY experiment_group
"""
        title = "Night performance by experiment group"
        note = "Compares the available experiment groups using cleaned night orders."

    else:
        sql = """
SELECT
    city,
    COUNT(*) AS night_orders,
    ROUND(AVG(cm_order), 2) AS avg_contribution_margin
FROM orders_post_launch
WHERE is_night = TRUE
GROUP BY city
ORDER BY avg_contribution_margin ASC
"""
        title = "Night contribution margin by city"
        note = (
            "Ranks cities by average night contribution margin. "
            "The canonical cm_order field includes allocated store costs."
        )

    return {
        "mode": "Verified Local SQL Engine",
        "title": title,
        "note": note,
        "sql": sql.strip(),
    }


def generate_sql(question: str, api_key: str | None = None) -> dict:
    """Generate SQL locally, or use OpenAI when an API key is supplied."""

    if not question or not question.strip():
        raise ValueError("Please enter a question.")

    # Keep the intentional guardrail demo deterministic, even with an API key.
    q = question.lower()
    if "raw utc" in q or "ignore store fixed" in q or "demo:" in q:
        return _local_sql(question)

    if api_key:
        try:
            from openai import OpenAI

            client = OpenAI(api_key=api_key)
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                temperature=0,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You generate DuckDB SELECT queries for the Zippto "
                            "Night Owl analytics project. Return only SQL, with "
                            "no Markdown fences or explanation. Use only the "
                            "orders_post_launch view and its actual project "
                            "columns. Use is_night, not hour_raw, for night "
                            "classification. Use cm_order for contribution "
                            "margin because it includes allocated store costs. "
                            "Never use DDL, DML, file-reading functions, or "
                            "multiple SQL statements."
                        ),
                    },
                    {"role": "user", "content": question},
                ],
            )

            generated = response.choices[0].message.content or ""
            generated = re.sub(r"^```(?:sql)?\s*", "", generated.strip(), flags=re.I)
            generated = re.sub(r"\s*```$", "", generated.strip())

            return {
                "mode": "OpenAI SQL Generator",
                "title": "AI-generated SQL",
                "note": (
                    "The SQL was generated by OpenAI. It must pass the local "
                    "read-only and project guardrail checks before execution."
                ),
                "sql": generated.strip(),
            }

        except Exception as exc:
            fallback = _local_sql(question)
            fallback["mode"] = "Verified Local SQL Engine — OpenAI fallback"
            fallback["note"] += (
                f" OpenAI was unavailable, so local SQL was used "
                f"({type(exc).__name__})."
            )
            return fallback

    return _local_sql(question)


def audit_sql_guardrails(sql: str) -> list[dict]:
    """Check SQL before it is allowed to execute."""

    checks = []

    def add(status: str, rule: str, detail: str) -> None:
        checks.append(
            {"status": status, "rule": rule, "detail": detail}
        )

    if not isinstance(sql, str) or not sql.strip():
        add("FAIL", "Non-empty SQL", "No SQL query was provided.")
        return checks

    # Remove comments before checking the statement.
    cleaned = re.sub(r"/\*.*?\*/", " ", sql, flags=re.S)
    cleaned = re.sub(r"--[^\n]*", " ", cleaned).strip()

    # Exactly one statement is allowed.
    statement = cleaned.rstrip().rstrip(";").strip()
    if ";" in statement:
        add("FAIL", "Single statement", "Multiple SQL statements are blocked.")
    else:
        add("PASS", "Single statement", "One SQL statement detected.")

    # Only SELECT or WITH ... SELECT statements are allowed.
    if not re.match(r"^(SELECT|WITH)\b", statement, flags=re.I):
        add("FAIL", "Read-only query", "Only SELECT or WITH queries are allowed.")
    else:
        add("PASS", "Read-only query", "Query starts with SELECT or WITH.")

    # Block commands and functions that can modify data or access external files.
    forbidden = [
        r"\bINSERT\b", r"\bUPDATE\b", r"\bDELETE\b",
        r"\bCREATE\b", r"\bDROP\b", r"\bALTER\b",
        r"\bTRUNCATE\b", r"\bCOPY\b", r"\bEXPORT\b",
        r"\bIMPORT\b", r"\bATTACH\b", r"\bDETACH\b",
        r"\bINSTALL\b", r"\bLOAD\b", r"\bPRAGMA\b",
        r"\bCALL\b", r"\bEXECUTE\b", r"\bPREPARE\b",
        r"\bSET\b", r"\bRESET\b", r"\bVACUUM\b",
        r"\bREAD_CSV\b", r"\bREAD_PARQUET\b",
        r"\bPARQUET_SCAN\b", r"\bCSV_SCAN\b",
        r"\bGLOB\b", r"\bHTTPFS\b", r"\bSQLITE_SCAN\b",
    ]

    found = [p for p in forbidden if re.search(p, statement, flags=re.I)]
    if found:
        add("FAIL", "Blocked operations", "Potentially unsafe SQL operation detected.")
    else:
        add("PASS", "Blocked operations", "No blocked operation detected.")

    # Only project views are allowed as data sources.
    cte_names = set(
        re.findall(
            r"(?:\bWITH\b|,)\s*([A-Za-z_]\w*)\s+AS\s*\(",
            statement,
            flags=re.I,
        )
    )

    sources = re.findall(
        r"\b(?:FROM|JOIN)\s+([A-Za-z_][A-Za-z0-9_]*)",
        statement,
        flags=re.I,
    )

    unknown_sources = [
        name for name in sources
        if name.lower() not in ALLOWED_TABLES
        and name.lower() not in {x.lower() for x in cte_names}
    ]

    if not sources:
        add("FAIL", "Approved data source", "Query must read from an approved project view.")
    elif unknown_sources:
        add(
            "FAIL",
            "Approved data source",
            "Query references a table outside the approved project views: "
            + ", ".join(unknown_sources),
        )
    else:
        add("PASS", "Approved data source", "Query uses approved project views.")

    # Known project data-quality traps.
    if re.search(r"\bhour_raw\b", statement, flags=re.I):
        add(
            "FAIL",
            "UTC-to-IST protection",
            "Raw hour_raw can misclassify orders. Use the cleaned is_night or hour_band fields.",
        )
    else:
        add(
            "PASS",
            "UTC-to-IST protection",
            "No raw hour_raw classification detected.",
        )

    asks_margin = bool(
        re.search(r"\b(margin|profit|profitability|cm|contribution)\b", statement, flags=re.I)
    )
    uses_canonical_margin = bool(
        re.search(r"\b(cm_order|cm_eff|allocated_store_cost)\b", statement, flags=re.I)
    )
    uses_pre_store_margin = bool(
        re.search(r"\b(cm_before_store)\b", statement, flags=re.I)
    )

    if asks_margin and uses_pre_store_margin and not uses_canonical_margin:
        add(
            "FAIL",
            "Store fixed-cost protection",
            "cm_before_store excludes allocated store costs. Use cm_order for canonical margin.",
        )
    elif asks_margin and not uses_canonical_margin:
        add(
            "WARN",
            "Store fixed-cost protection",
            "Confirm that the query includes store fixed costs. Prefer cm_order.",
        )
    else:
        add(
            "PASS",
            "Store fixed-cost protection",
            "Canonical contribution margin field detected or margin is not requested.",
        )

    return checks


def _create_views(connection: duckdb.DuckDBPyConnection) -> None:
    """Register available project Parquet marts as read-only SQL views."""

    files = {
        "orders_post_launch": "orders_post_launch.parquet",
        "store_night_spine": "store_night_spine.parquet",
        "hour_audit": "hour_audit.parquet",
        "cohort_retention": "cohort_retention.parquet",
        "city_spelling_audit": "city_spelling_audit.parquet",
        "store_summary": "store_summary.parquet",
    }

    for view_name, filename in files.items():
        path = MART_DIR / filename
        if path.exists():
            safe_path = path.as_posix().replace("'", "''")
            connection.execute(
                f"CREATE VIEW {view_name} AS "
                f"SELECT * FROM read_parquet('{safe_path}')"
            )

    if "orders_post_launch" in [
        row[0]
        for row in connection.execute("SHOW TABLES").fetchall()
    ]:
        connection.execute(
            "CREATE VIEW fact_delivered_orders AS "
            "SELECT * FROM orders_post_launch"
        )


def execute_safe_sql(sql: str):
    """
    Return (DataFrame, error, checks).

    Queries that fail any guardrail are never executed.
    """

    checks = audit_sql_guardrails(sql)

    if any(item["status"] == "FAIL" for item in checks):
        return None, "SQL blocked by the guardrail. Review the FAIL checks above.", checks

    connection = None

    try:
        if not MART_DIR.exists():
            raise FileNotFoundError(
                f"Data mart folder not found: {MART_DIR}"
            )

        connection = duckdb.connect(database=":memory:")
        _create_views(connection)

        available = {
            row[0].lower()
            for row in connection.execute("SHOW TABLES").fetchall()
        }

        required = {
            name.lower()
            for name in re.findall(
                r"\b(?:FROM|JOIN)\s+([A-Za-z_][A-Za-z0-9_]*)",
                sql,
                flags=re.I,
            )
        }

        missing = required - available
        if missing:
            raise FileNotFoundError(
                "Required data mart view(s) are missing: "
                + ", ".join(sorted(missing))
            )

        result = connection.execute(sql).df()
        return result, None, checks

    except Exception as exc:
        return None, f"{type(exc).__name__}: {exc}", checks

    finally:
        if connection is not None:
            connection.close()
