"""Rule tests on a small log I wrote by hand: one case that breaks each rule, plus clean ones."""

import duckdb
import pandas as pd
import pytest

from p2p.conformance import RULES, build_case_rules, rule_summary

AFTER = "3-way match, invoice after GR"
BEFORE = "3-way match, invoice before GR"

# (case_id, item_category, [(activity, day of January 2018)])
CASES = [
    ("clean", BEFORE, [
        ("Create Purchase Order Item", 1), ("Vendor creates invoice", 3),
        ("Record Goods Receipt", 5), ("Record Invoice Receipt", 6), ("Clear Invoice", 30),
    ]),
    ("r1_maverick", BEFORE, [
        ("Vendor creates invoice", 1), ("Create Purchase Order Item", 4),
        ("Record Goods Receipt", 5), ("Record Invoice Receipt", 6), ("Clear Invoice", 30),
    ]),
    ("r2_no_gr", BEFORE, [
        ("Create Purchase Order Item", 1), ("Record Invoice Receipt", 6), ("Clear Invoice", 30),
    ]),
    ("r3_paid_first", BEFORE, [
        ("Create Purchase Order Item", 1), ("Record Invoice Receipt", 3),
        ("Clear Invoice", 4), ("Record Goods Receipt", 10),
    ]),
    ("r4_no_invoice", BEFORE, [
        ("Create Purchase Order Item", 1), ("Record Goods Receipt", 5), ("Clear Invoice", 30),
    ]),
    ("r5_price_after_gr", BEFORE, [
        ("Create Purchase Order Item", 1), ("Record Goods Receipt", 5), ("Change Price", 7),
        ("Record Invoice Receipt", 8), ("Clear Invoice", 30),
    ]),
    ("r6_invoice_first", AFTER, [
        ("Create Purchase Order Item", 1), ("Record Invoice Receipt", 3),
        ("Record Goods Receipt", 5), ("Clear Invoice", 30),
    ]),
    ("typo_vendor_date", BEFORE, [  # vendor typed 1948: data error, not maverick buying
        ("Create Purchase Order Item", 1), ("Record Goods Receipt", 5),
        ("Record Invoice Receipt", 6), ("Clear Invoice", 30),
    ]),
]  # fmt: skip

EXPECTED = {
    "clean": set(),
    "r1_maverick": {"R1"},
    "r2_no_gr": {"R2"},
    "r3_paid_first": {"R3"},
    "r4_no_invoice": {"R4"},
    "r5_price_after_gr": {"R5"},
    "r6_invoice_first": {"R6"},
    "typo_vendor_date": set(),
}


@pytest.fixture(scope="module")
def con():
    rows = [
        (case_id, activity, pd.Timestamp(2018, 1, day, tz="UTC"), category, 100.0)
        for case_id, category, events in CASES
        for activity, day in events
    ]
    rows.append(
        ("typo_vendor_date", "Vendor creates invoice", pd.Timestamp(1948, 1, 26, tz="UTC"),
         BEFORE, 100.0)
    )  # fmt: skip
    df = pd.DataFrame(rows, columns=["case_id", "activity", "ts", "item_category", "net_worth_eur"])
    df["spend_area"], df["vendor"], df["vendor_name"] = "Area", "V1", "Vendor 1"

    con = duckdb.connect()
    con.register("events", df)
    build_case_rules(con)
    return con


@pytest.mark.parametrize("case_id", EXPECTED)
def test_each_case_breaks_exactly_the_expected_rules(con, case_id):
    codes = [r.code for r in RULES]
    row = con.sql(
        f"SELECT {', '.join(codes)} FROM case_rules WHERE case_id = '{case_id}'"
    ).fetchall()[0]
    broken = {code for code, flag in zip(codes, row) if flag}
    assert broken == EXPECTED[case_id]


def test_summary_counts_one_case_per_rule(con):
    summary = rule_summary(con)
    assert summary["cases"].tolist() == [1] * len(RULES)
    assert summary["po_value_eur"].tolist() == [100.0] * len(RULES)
