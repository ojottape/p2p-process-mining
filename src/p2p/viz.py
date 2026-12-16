"""Process maps with pm4py (directly-follows graphs rendered by Graphviz)."""

import os
import shutil
from pathlib import Path

import pandas as pd

# winget installs Graphviz but doesn't put it on PATH, so look in the default folder too
WINDOWS_GRAPHVIZ = Path(r"C:\Program Files\Graphviz\bin")

# The vendor types these dates in by hand (some say 1948), so they are useless for timing
VENDOR_ACTIVITIES = ("Vendor creates invoice", "Vendor creates debit memo")


def ensure_graphviz() -> None:
    if shutil.which("dot"):
        return
    if (WINDOWS_GRAPHVIZ / "dot.exe").exists():
        os.environ["PATH"] = f"{WINDOWS_GRAPHVIZ}{os.pathsep}{os.environ['PATH']}"
        return
    raise RuntimeError("Graphviz not found. Install it: winget install Graphviz.Graphviz")


def to_pm4py(events: pd.DataFrame) -> pd.DataFrame:
    import pm4py

    df = events.rename(
        columns={"case_id": "case:concept:name", "activity": "concept:name", "ts": "time:timestamp"}
    )
    return pm4py.format_dataframe(df)


def keep_frequent(dfg: dict, start: dict, end: dict, min_share: float):
    """Hide anything rarer than ``min_share`` of the busiest edge.

    Without this the map has a few hundred arrows and nobody can read it.
    """
    cut = max(dfg.values()) * min_share
    dfg = {edge: n for edge, n in dfg.items() if n >= cut}
    start = {a: n for a, n in start.items() if n >= cut}
    end = {a: n for a, n in end.items() if n >= cut}
    return dfg, start, end


def save_frequency_map(log: pd.DataFrame, path: Path, min_share: float = 0.02) -> Path:
    import pm4py

    ensure_graphviz()
    dfg, start, end = keep_frequent(*pm4py.discover_dfg(log), min_share)
    path.parent.mkdir(parents=True, exist_ok=True)
    pm4py.save_vis_dfg(dfg, start, end, str(path), rankdir="TB")
    return path


def save_performance_map(log: pd.DataFrame, path: Path, min_share: float = 0.02) -> Path:
    # Same edges as the frequency map (picked by count, not time), so the two can be compared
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
