"""P2P process mining dashboard.

Run:
    uv run streamlit run app/dashboard.py
"""

import tempfile
from pathlib import Path

import pandas as pd
import streamlit as st

from p2p import viz
from p2p.cases import case_table
from p2p.conformance import RULES
from p2p.load import EVENTS_PARQUET, connect

st.set_page_config(page_title="P2P Process Mining", layout="wide")


@st.cache_data(show_spinner="Loading the event log...")
def load_cases() -> pd.DataFrame:
    return case_table(connect())


@st.cache_data(show_spinner="Drawing the process map...")
def process_maps(case_ids: tuple[str, ...]) -> tuple[bytes, bytes]:
    """Frequency and performance maps for the given cases (PNG bytes)."""
    con = connect()
    con.register("selected", pd.DataFrame({"case_id": case_ids}))
    events = con.sql(f"""
        SELECT e.case_id, e.activity, e.ts
        FROM events e JOIN selected USING (case_id)
        WHERE e.activity NOT IN {viz.VENDOR_ACTIVITIES}
    """).df()
    log = viz.to_pm4py(events)
    with tempfile.TemporaryDirectory() as tmp:
        freq = viz.save_frequency_map(log, Path(tmp) / "freq.png").read_bytes()
        perf = viz.save_performance_map(log, Path(tmp) / "perf.png").read_bytes()
    return freq, perf


def pct(series: pd.Series) -> str:
    return f"{100 * series.mean():.1f}%"


if not EVENTS_PARQUET.exists():
    st.error(
        "No data yet. Run `uv run python scripts/download.py` and `uv run python -m p2p.load`."
    )
    st.stop()

cases = load_cases()

# ---- Filters -------------------------------------------------------------------------
st.sidebar.header("Filters")
categories = st.sidebar.multiselect(
    "Item category (matching flow)",
    sorted(cases["item_category"].unique()),
    default=["3-way match, invoice before GR"],
)
areas = st.sidebar.multiselect("Spend area", sorted(cases["spend_area"].unique()))

view = cases
if categories:
    view = view[view["item_category"].isin(categories)]
if areas:
    view = view[view["spend_area"].isin(areas)]

st.sidebar.caption(f"{len(view):,} of {len(cases):,} order items selected")
st.sidebar.markdown(
    "Data: [BPI Challenge 2019](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1)"
)

st.title("Purchase-to-pay: how the process really runs")

if view.empty:
    st.warning("No order items match the filters.")
    st.stop()

overview, process, waste, compliance = st.tabs(
    ["Overview", "Process map", "Delays and rework", "Compliance"]
)

# ---- Overview ------------------------------------------------------------------------
with overview:
    paid = view.dropna(subset=["days_po_to_clear"])
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Order items", f"{len(view):,}")
    c2.metric("Follow the happy path", pct(view["happy_path"]))
    c3.metric(
        "Order to payment (median)",
        f"{paid['days_po_to_clear'].median():.0f} days" if len(paid) else "n/a",
    )
    c4.metric("With a payment block", pct(view["payment_block"]))
    c5.metric("Break a rule", pct(view["any_violation"]))

    st.subheader("Most common variants")
    variants = view["variant"].value_counts().head(10).rename("items").to_frame()
    variants["share"] = (100 * variants["items"] / len(view)).round(1).astype(str) + "%"
    st.dataframe(variants, width="stretch")

    st.subheader("Order items created per month")
    monthly = view.set_index("po")["case_id"].resample("MS").count().rename("order items")
    monthly.index = monthly.index.strftime("%Y-%m")
    st.bar_chart(monthly)

# ---- Process map ---------------------------------------------------------------------
with process:
    st.caption(
        "Arrows used less than 2% as often as the busiest one are hidden. "
        "Vendor-typed events are left out (their dates are not system timestamps)."
    )
    sample = view["case_id"]
    if len(sample) > 60_000:
        sample = sample.sample(60_000, random_state=0)
        st.info("Map drawn from a random sample of 60,000 order items, to stay fast.")
    freq_png, perf_png = process_maps(tuple(sorted(sample)))
    left, right = st.columns(2)
    left.markdown("**How often** (number on each arrow)")
    left.image(freq_png)
    right.markdown("**How long** (median time on each arrow; red is slow)")
    right.image(perf_png)

# ---- Delays and rework ---------------------------------------------------------------
with waste:
    st.markdown(
        "Paid order items, split by whether the invoice was blocked for payment "
        "and whether the order was changed (price or quantity)."
    )
    paid = view.dropna(subset=["days_po_to_clear"])
    impact = (
        paid.groupby(["payment_block", "order_changed"])
        .agg(
            items=("case_id", "count"),
            invoice_to_payment_days=("days_invoice_to_clear", "median"),
            order_to_payment_days=("days_po_to_clear", "median"),
        )
        .round(1)
        .reset_index()
    )
    st.dataframe(impact, width="stretch", hide_index=True)

    st.subheader("By spend area")
    by_area = (
        view.groupby("spend_area")
        .agg(
            items=("case_id", "count"),
            blocked=("payment_block", "mean"),
            changed=("order_changed", "mean"),
        )
        .query("items >= 500")
        .sort_values("items", ascending=False)
    )
    by_area[["blocked", "changed"]] = (100 * by_area[["blocked", "changed"]]).round(1)
    st.bar_chart(by_area[["blocked", "changed"]], stack=False, y_label="% of order items")
    st.dataframe(by_area, width="stretch")

# ---- Compliance ----------------------------------------------------------------------
with compliance:
    rows = []
    for rule in RULES:
        hit = view[view[rule.code]]
        rows.append(
            {
                "rule": rule.code,
                "title": rule.title,
                "items": len(hit),
                "% of items": round(100 * len(hit) / len(view), 2),
                "order value (EUR)": round(hit["po_value_eur"].sum()),
                "why it matters": rule.why,
            }
        )
    st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
    st.caption("Order value is the value of the order items involved, not a loss.")

    st.subheader("Vendors behind the violations")
    rule_codes = [r.code for r in RULES]
    vendors = (
        view.groupby("vendor")
        .agg(items=("case_id", "count"), violations=("any_violation", "sum"))
        .join(view.groupby("vendor")[rule_codes].sum())
        .query("violations > 0")
        .sort_values("violations", ascending=False)
    )
    vendors["cumulative share"] = (
        100 * vendors["violations"].cumsum() / vendors["violations"].sum()
    ).round(1)
    st.dataframe(vendors.head(15), width="stretch")

    st.subheader("Order items to review")
    chosen = st.selectbox(
        "Rule", rule_codes, format_func=lambda c: f"{c} · {RULES[rule_codes.index(c)].title}"
    )
    to_review = view.loc[
        view[chosen],
        ["case_id", "vendor", "spend_area", "item_category", "po_value_eur", "po", "variant"],
    ].sort_values("po_value_eur", ascending=False)
    st.dataframe(to_review, width="stretch", hide_index=True)
    st.download_button(
        "Download as CSV",
        to_review.to_csv(index=False).encode("utf-8"),
        file_name=f"p2p_{chosen}_items.csv",
        mime="text/csv",
    )
