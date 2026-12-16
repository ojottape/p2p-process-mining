# P2P Process Mining

[![CI](https://github.com/ojottape/p2p-process-mining/actions/workflows/ci.yml/badge.svg)](https://github.com/ojottape/p2p-process-mining/actions/workflows/ci.yml)

Process mining of a real purchase-to-pay (P2P) event log: how purchasing really runs in a large company, where it waits, and how much of it breaks the 3-way match.

The result is three recommendations a process consultant would bring to the purchasing and accounts-payable teams: [docs/findings.md](docs/findings.md).

![Process map, main flow](docs/img/dfg_frequency.png)

## The data

[BPI Challenge 2019](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1) (4TU.ResearchData): the purchasing log of a multinational in paints and coatings, with 1.6 million events. Each case is one purchase order item (251,734 in 2018).

The activities map to the usual SAP P2P steps:

| Event log activity | SAP transaction |
|---|---|
| Create Purchase Requisition Item | ME51N |
| Create Purchase Order Item | ME21N |
| Record Goods Receipt | MIGO |
| Record Invoice Receipt | MIRO |
| Clear Invoice | F110 / F-53 |

## Findings

- The happy path (order → goods receipt → invoice → payment) is only **33%** of order items, and **81%** of orders have no purchase requisition.
- The core control works: **97.6%** of paid items fit the expected model, and goods-receipt-based invoice verification is never bypassed.
- The cost is in waiting and rework. A **payment block** (22% of items) adds **18 days** from invoice to payment; a **changed order** (11%) adds **21 days** from order to payment.
- **3%** of items break a 3-way match rule, and the violations are concentrated: one vendor is 16% of them, ten vendors are 41%.

Recommendations: stop retroactive ordering at the few vendors that cause it, cut payment blocks at the source, and get the order right the first time. Details, measures and limits in [docs/findings.md](docs/findings.md).

## How it was done

| Notebook | Question | Techniques |
|---|---|---|
| [01 · exploration](notebooks/01_explore.ipynb) | What is in the log, and is it clean? | SQL aggregates, data quality checks |
| [02 · discovery](notebooks/02_discovery.ipynb) | What does the real process look like, and where does it wait? | variants, directly-follows graph with `LEAD`, cycle times |
| [03 · conformance](notebooks/03_conformance.ipynb) | Does it follow the rules? | token replay on a Petri net, 3-way match rules in SQL |

The six business rules live in [src/p2p/conformance.py](src/p2p/conformance.py) and are tested on a hand-made log in [tests/test_conformance.py](tests/test_conformance.py).

The **dashboard** (one page, in Portuguese) answers four questions for the selected period, purchase type and spend area: what delays payment, where it happens, who breaks the rules (with a CSV list of items to review), and how the process flows.

## Stack

- **DuckDB** for the analysis in SQL
- **pm4py** for process discovery and conformance checking, **Graphviz** to draw the maps
- **Streamlit** for the dashboard
- **uv** for Python, environments and packages; **pytest**, **ruff** and GitHub Actions

## How to run

Install [uv](https://docs.astral.sh/uv/) and [Graphviz](https://graphviz.org/download/) (Windows: `winget install Graphviz.Graphviz`), then:

```powershell
uv sync
uv run python scripts/download.py      # ~730 MB, checked by MD5
uv run python -m p2p.load              # XES -> data/processed/events.parquet
uv run streamlit run app/dashboard.py  # dashboard on http://localhost:8501
uv run pytest
```

The notebooks run in VS Code or Jupyter with the `.venv` kernel.

## Layout

```
scripts/     download the log, run a SQL file
src/p2p/     load (XES -> Parquet), viz (process maps), conformance (rules), cases (per-case table)
sql/         DuckDB queries
notebooks/   exploration, discovery, conformance
app/         Streamlit dashboard
tests/       pytest
docs/        findings, study plan, images
```

## License note

pm4py is licensed under AGPL v3. This project is open source, so it can use it freely.
