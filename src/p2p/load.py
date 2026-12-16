"""Load the BPI Challenge 2019 event log.

The raw log is XES (XML), slow to parse. ``convert`` parses it once with pm4py
and writes a Parquet file; everything else reads the Parquet with DuckDB.
"""

from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW_XES = ROOT / "data" / "raw" / "BPI_Challenge_2019.xes"
EVENTS_PARQUET = ROOT / "data" / "processed" / "events.parquet"

# XES attribute names -> short snake_case column names
COLUMNS = {
    "case:concept:name": "case_id",
    "concept:name": "activity",
    "time:timestamp": "ts",
    "org:resource": "resource",
    "Cumulative net worth (EUR)": "net_worth_eur",
    "case:Purchasing Document": "po_document",
    "case:Item": "po_item",
    "case:Item Type": "item_type",
    "case:Item Category": "item_category",
    "case:Spend area text": "spend_area",
    "case:Spend classification text": "spend_class",
    "case:Sub spend area text": "sub_spend_area",
    "case:Company": "company",
    "case:Vendor": "vendor",
    "case:Name": "vendor_name",
    "case:Document Type": "document_type",
    "case:Source": "source_system",
    "case:GR-Based Inv. Verif.": "gr_based_iv",
    "case:Goods Receipt": "goods_receipt_flag",
}


def convert(xes: Path = RAW_XES, out: Path = EVENTS_PARQUET) -> Path:
    """Parse the XES log and save the events as Parquet."""
    import pm4py  # imported here: slow import, only needed once

    df = pm4py.read_xes(str(xes))
    df = df.rename(columns=COLUMNS)
    df = df[[c for c in COLUMNS.values() if c in df.columns]]
    df["ts"] = pd.to_datetime(df["ts"], utc=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out, index=False)
    return out


def connect(parquet: Path = EVENTS_PARQUET) -> duckdb.DuckDBPyConnection:
    """Open an in-memory DuckDB with an ``events`` view over the Parquet file."""
    con = duckdb.connect()
    con.execute("SET TimeZone = 'UTC'")  # show timestamps as stored, not in local time
    con.execute(f"CREATE VIEW events AS SELECT * FROM read_parquet('{parquet.as_posix()}')")
    return con


if __name__ == "__main__":
    print(f"Saved {convert()}")
