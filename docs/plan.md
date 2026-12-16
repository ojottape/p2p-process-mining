# Study plan

About 3 weeks at 1–2 hours a day.

## Week 0: setup

- [x] Install uv and Python 3.12
- [x] Create the repository and the project layout
- [x] Download script with MD5 check
- [x] Convert the XES log to Parquet and take a first look

## Week 1: foundations and exploration

Study:
- Process mining concepts: case, activity, timestamp, variant, directly-follows graph (DFG). Free course "Process Mining: Data Science in Action" (Coursera, audit mode), modules 1–2.
- P2P in SAP and the matching flows: 3-way match with invoice after or before goods receipt, 2-way match, consignment.

Practice:
- Count cases, events and activities in DuckDB; break them down by item category and vendor.
- [x] Deliverable: `notebooks/01_explore.ipynb`.

## Week 2: discovery and performance

Study: DFG, Inductive Miner, variants; SQL window functions (`LAG`, `LEAD`, `ROW_NUMBER`).

Practice:
- [x] Process map (DFG) and top variants.
- [x] Time between activities; bottlenecks.
- [x] Rework: repeated activities in the same case, and the days it adds.
- [x] Deliverable: `notebooks/02_discovery.ipynb`, maps in `docs/img/`.

## Week 3: conformance and product

Study: conformance checking (token replay, fitness); Streamlit.

Practice:
- [x] Token replay against a normative model: `notebooks/03_conformance.ipynb`.
- [x] Compliance rules in SQL: invoice before order, payment without goods receipt, price change after goods receipt (six rules, `src/p2p/conformance.py`).
- [x] Streamlit dashboard: overview, process map, delays and rework, compliance.
- [x] `docs/findings.md` with three improvement recommendations.
- [x] pytest on a small hand-made log; CI on GitHub Actions.

## Week 4 (optional): showcase

- [x] Publish the repository on GitHub and check that CI passes.
- [ ] README with dashboard screenshots and a short video or GIF.
- [ ] LinkedIn post.
