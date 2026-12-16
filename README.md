# P2P Process Mining

Process mining of a real purchase-to-pay (P2P) event log: how purchasing really runs in a large company, where it gets stuck, and how much of it breaks the expected flow.

> Work in progress. See the [study plan](docs/plan.md).

## The data

[BPI Challenge 2019](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1) (4TU.ResearchData): the purchasing log of a multinational in paints and coatings, with about 1.5 million events. Each case is one purchase order item.

The activities map to the usual SAP P2P steps:

| Event log activity | SAP transaction |
|---|---|
| Create Purchase Requisition Item | ME51N |
| Create Purchase Order Item | ME21N |
| Record Goods Receipt | MIGO |
| Record Invoice Receipt | MIRO |
| Clear Invoice | F110 / F-53 |

## First findings

![Process map, main flow](docs/img/dfg_frequency.png)

- The happy path (order → goods receipt → invoice → payment) is only **33%** of order items. Most orders have no purchase requisition.
- Order to payment takes **77 days** (median). Most of it is the payment term.
- A **payment block** adds about **18 days** between invoice and payment. A **changed order** (price or quantity) adds about **21 days** to the cycle.
- Blocks and changes concentrate in Packaging, Trading & End Products and raw-material areas.

Details: [01 · exploration](notebooks/01_explore.ipynb), [02 · discovery](notebooks/02_discovery.ipynb).

## Business questions

1. What is the real flow, compared with the expected one?
2. Where does the process get stuck, and for how long?
3. How many items break the 3-way match (order × goods receipt × invoice)?
4. How many invoices arrive before the order ("maverick buying")?
5. How much rework is there (price or quantity changes)?

## Stack

- **DuckDB** for the analysis in SQL
- **pm4py** for process discovery and conformance checking
- **Streamlit** for the dashboard
- **uv** for Python, environments and packages; **pytest** and **ruff**

## How to run

Install [uv](https://docs.astral.sh/uv/), then:

```powershell
uv sync
uv run python scripts/download.py      # ~730 MB, checked by MD5
uv run python -m p2p.load              # XES -> data/processed/events.parquet
uv run python scripts/run_sql.py sql/01_overview.sql
uv run pytest
```

## Layout

```
scripts/     download and helper scripts
src/p2p/     Python package: load, metrics, conformance
sql/         DuckDB queries
notebooks/   exploration, discovery, conformance
app/         Streamlit dashboard
tests/       pytest
docs/        process analysis and findings
```

## License note

pm4py is licensed under AGPL v3. This project is open source, so it can use it freely.
