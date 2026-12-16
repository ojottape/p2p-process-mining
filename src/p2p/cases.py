"""One row per case with milestones, durations and flags: the table behind the dashboard."""

import duckdb
import pandas as pd

from p2p.conformance import RULES, any_violation_sql, build_case_rules
from p2p.viz import VENDOR_ACTIVITIES

HAPPY_PATH = (
    "Create Purchase Order Item > Record Goods Receipt > Record Invoice Receipt > Clear Invoice"
)


def case_table(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Build the per-case table from the ``events`` view."""
    build_case_rules(con)
    rule_cols = ", ".join(f"r.{rule.code}" for rule in RULES)
    return con.sql(f"""
        WITH per_case AS (
            SELECT
                case_id,
                string_agg(activity, ' > ' ORDER BY ts, activity)
                    FILTER (WHERE activity NOT IN {VENDOR_ACTIVITIES})          AS variant,
                bool_or(activity = 'Remove Payment Block')                      AS payment_block,
                bool_or(activity IN ('Change Price', 'Change Quantity'))        AS order_changed,
                bool_or(activity = 'Create Purchase Requisition Item')          AS has_requisition
            FROM events
            GROUP BY case_id
        )
        SELECT
            r.case_id,
            r.item_category,
            coalesce(nullif(r.spend_area, ''), '(blank)')       AS spend_area,
            r.vendor,
            r.po_value_eur,
            r.po,
            date_diff('second', r.po, r.cleared) / 86400.0      AS days_po_to_clear,
            date_diff('second', r.ir, r.cleared) / 86400.0      AS days_invoice_to_clear,
            p.variant,
            p.variant = '{HAPPY_PATH}'                          AS happy_path,
            p.payment_block,
            p.order_changed,
            p.has_requisition,
            {rule_cols},
            ({any_violation_sql()})                             AS any_violation
        FROM case_rules r
        JOIN per_case p USING (case_id)
    """).df()
