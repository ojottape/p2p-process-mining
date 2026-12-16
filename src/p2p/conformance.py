"""Conformance of the P2P log: business rules in SQL and a normative model for pm4py.

Rules are checked per case (purchase order item) on a table of milestones built
from the ``events`` view. The same code feeds the notebook, the dashboard and the tests.
"""

from dataclasses import dataclass

import duckdb
import pandas as pd

THREE_WAY = ("3-way match, invoice before GR", "3-way match, invoice after GR")

# Vendor-typed dates before this are typing errors (1948, 1993...), not maverick buying
VENDOR_DATE_FLOOR = "2017-01-01"

# Expected flow as a pm4py process tree:
# optional requisition, then order, then goods receipt(s) and invoice(s) in any order, then payment(s)
NORMATIVE_TREE = (
    "->( X( tau, 'Create Purchase Requisition Item' ), 'Create Purchase Order Item', "
    "+( *( 'Record Goods Receipt', tau ), *( 'Record Invoice Receipt', tau ) ), "
    "*( 'Clear Invoice', tau ) )"
)
NORMATIVE_ACTIVITIES = (
    "Create Purchase Requisition Item",
    "Create Purchase Order Item",
    "Record Goods Receipt",
    "Record Invoice Receipt",
    "Clear Invoice",
)


@dataclass(frozen=True)
class Rule:
    code: str
    title: str
    why: str
    condition: str  # SQL over the case_milestones columns


RULES = (
    Rule(
        "R1",
        "Invoice dated before the order",
        "Maverick buying: the purchase happened first and the order was created afterwards.",
        f"vendor_invoice >= TIMESTAMP '{VENDOR_DATE_FLOOR}' "
        "AND date_trunc('day', vendor_invoice) < date_trunc('day', po)",
    ),
    Rule(
        "R2",
        "Paid without goods receipt",
        "A 3-way item was paid although no goods receipt was ever posted.",
        f"item_category IN {THREE_WAY} AND cleared IS NOT NULL AND gr IS NULL",
    ),
    Rule(
        "R3",
        "Paid before goods receipt",
        "A 3-way item was paid before the goods arrived.",
        f"item_category IN {THREE_WAY} AND cleared < gr",
    ),
    Rule(
        "R4",
        "Paid without invoice",
        "A payment was cleared with no invoice recorded for the item.",
        "cleared IS NOT NULL AND ir IS NULL",
    ),
    Rule(
        "R5",
        "Price changed after goods receipt",
        "The agreed price moved after delivery, so the invoice will not match the order.",
        "last_price_change > gr",
    ),
    Rule(
        "R6",
        "Invoice before receipt where GR-based invoice verification applies",
        "For 'invoice after GR' items the system should not accept the invoice first.",
        "item_category = '3-way match, invoice after GR' AND ir < gr",
    ),
)

MILESTONES_SQL = """
SELECT
    case_id,
    any_value(item_category)                                          AS item_category,
    any_value(spend_area)                                             AS spend_area,
    any_value(vendor)                                                 AS vendor,
    any_value(vendor_name)                                            AS vendor_name,
    max(net_worth_eur) FILTER (WHERE activity = 'Create Purchase Order Item') AS po_value_eur,
    min(ts) FILTER (WHERE activity = 'Create Purchase Order Item')    AS po,
    min(ts) FILTER (WHERE activity = 'Vendor creates invoice')        AS vendor_invoice,
    min(ts) FILTER (WHERE activity = 'Record Goods Receipt')          AS gr,
    min(ts) FILTER (WHERE activity = 'Record Invoice Receipt')        AS ir,
    min(ts) FILTER (WHERE activity = 'Clear Invoice')                 AS cleared,
    max(ts) FILTER (WHERE activity = 'Change Price')                  AS last_price_change
FROM events
GROUP BY case_id
"""


def build_case_rules(con: duckdb.DuckDBPyConnection) -> None:
    """Create the temp table ``case_rules``: one row per case, milestones plus one flag per rule."""
    flags = ",\n    ".join(f"coalesce({r.condition}, false) AS {r.code}" for r in RULES)
    con.execute(
        f"CREATE OR REPLACE TEMP TABLE case_rules AS\n"
        f"SELECT *,\n    {flags}\nFROM ({MILESTONES_SQL})"
    )


def rule_summary(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Cases and order value (EUR) breaking each rule. Needs ``build_case_rules`` first."""
    parts = [
        f"""SELECT '{r.code}' AS rule, '{r.title}' AS title,
            count(*) FILTER (WHERE {r.code}) AS cases,
            round(100.0 * count(*) FILTER (WHERE {r.code}) / count(*), 2) AS pct_cases,
            round(sum(po_value_eur) FILTER (WHERE {r.code})) AS po_value_eur
        FROM case_rules"""
        for r in RULES
    ]
    return con.sql(" UNION ALL ".join(parts) + " ORDER BY rule").df()


def any_violation_sql() -> str:
    """SQL condition true when a case breaks at least one rule."""
    return " OR ".join(r.code for r in RULES)


def normative_net():
    """Petri net (net, initial marking, final marking) of the expected flow."""
    import pm4py

    return pm4py.convert_to_petri_net(pm4py.parse_process_tree(NORMATIVE_TREE))


def token_replay(log: pd.DataFrame, net, im, fm) -> pd.DataFrame:
    """Replay each case on the net; one row per case with ``is_fit`` and ``trace_fitness``."""
    import pm4py
    from pm4py.util import constants

    constants.SHOW_PROGRESS_BAR = False  # no progress bar in notebooks or the dashboard
    return pm4py.conformance_diagnostics_token_based_replay(
        log, net, im, fm, return_diagnostics_dataframe=True
    )
