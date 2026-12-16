"""Process maps with pm4py (directly-follows graphs rendered by Graphviz)."""

import os
import shutil
from pathlib import Path

import pandas as pd

# Graphviz on Windows does not add itself to PATH when installed silently (winget)
WINDOWS_GRAPHVIZ = Path(r"C:\Program Files\Graphviz\bin")

# Activities typed by the vendor: their timestamps are not system timestamps
VENDOR_ACTIVITIES = ("Vendor creates invoice", "Vendor creates debit memo")


def ensure_graphviz() -> None:
    """Make the Graphviz ``dot`` program findable, or fail with a clear message."""
    if shutil.which("dot"):
        return
    if (WINDOWS_GRAPHVIZ / "dot.exe").exists():
        os.environ["PATH"] = f"{WINDOWS_GRAPHVIZ}{os.pathsep}{os.environ['PATH']}"
        return
    raise RuntimeError("Graphviz not found. Install it: winget install Graphviz.Graphviz")


def to_pm4py(events: pd.DataFrame) -> pd.DataFrame:
    """Rename our columns to the names pm4py expects."""
    import pm4py

    df = events.rename(
        columns={"case_id": "case:concept:name", "activity": "concept:name", "ts": "time:timestamp"}
    )
    return pm4py.format_dataframe(df)


def keep_frequent(dfg: dict, start: dict, end: dict, min_share: float):
    """Drop edges, start and end activities below ``min_share`` of the most frequent edge."""
    cut = max(dfg.values()) * min_share
    dfg = {edge: n for edge, n in dfg.items() if n >= cut}
    start = {a: n for a, n in start.items() if n >= cut}
    end = {a: n for a, n in end.items() if n >= cut}
    return dfg, start, end


def save_frequency_map(log: pd.DataFrame, path: Path, min_share: float = 0.02) -> Path:
    """Save a directly-follows graph with edge counts."""
    import pm4py

    ensure_graphviz()
    dfg, start, end = keep_frequent(*pm4py.discover_dfg(log), min_share)
    path.parent.mkdir(parents=True, exist_ok=True)
    pm4py.save_vis_dfg(dfg, start, end, str(path), rankdir="TB")
    return path


def save_performance_map(log: pd.DataFrame, path: Path, min_share: float = 0.02) -> Path:
    """Save a directly-follows graph with the median time on each edge.

    Edges are chosen by frequency (as in the frequency map), so the two maps match.
    """
    import pm4py

    ensure_graphviz()
    freq, start, end = keep_frequent(*pm4py.discover_dfg(log), min_share)
    perf, _, _ = pm4py.discover_performance_dfg(log)
    perf = {edge: stats for edge, stats in perf.items() if edge in freq}
    path.parent.mkdir(parents=True, exist_ok=True)
    pm4py.save_vis_performance_dfg(
        perf, start, end, str(path), aggregation_measure="median", rankdir="TB"
    )
    return path


def save_petri_net(net, im, fm, path: Path) -> Path:
    """Save a Petri net picture, left to right."""
    import pm4py

    ensure_graphviz()
    path.parent.mkdir(parents=True, exist_ok=True)
    pm4py.save_vis_petri_net(net, im, fm, str(path), rankdir="LR")
    return path
