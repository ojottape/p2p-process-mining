# Findings and recommendations

Purchase-to-pay process of a multinational in paints and coatings, from the BPI Challenge 2019 event log: 251,734 purchase order items created in 2018, 1.6 million events.

The analysis is in three notebooks: [exploration](../notebooks/01_explore.ipynb), [discovery](../notebooks/02_discovery.ipynb) and [conformance](../notebooks/03_conformance.ipynb). The dashboard (`app/dashboard.py`) shows the same numbers with filters.

## Summary

The core control works. **97.6%** of paid items follow the expected flow (order → goods receipt and invoice → payment), and where the system enforces goods-receipt-based invoice verification it is never bypassed.

The cost is in **waiting and rework**, not in fraud:

| Issue | Items | Effect |
|---|---|---|
| Invoice blocked for payment | 55,839 (22%) | +18 days from invoice to payment (median) |
| Order changed after creation (price or quantity) | 26,489 (11%) | +21 days from order to payment (median) |
| Invoice dated before the order | 3,621 (1.4%) | €49 M of orders created after the fact |
| Price changed after goods receipt | 3,331 (1.3%) | €94 M of orders re-priced after delivery |
| Paid without full 3-way evidence | ~1,000 (0.4%) | €1.9 M of orders |

A clean item takes **71 days** from order to payment; an item with both a block and a change takes **101 days**.

## Recommendation 1: stop retroactive ordering at the few vendors that cause it

**Finding.** Violations are concentrated. One vendor has the invoice dated before the order on **1,215 of its 1,263 items**: alone it is **16%** of all rule violations. The top 10 vendors are **41%**. The median invoice is 13 days older than its order, which points to orders created afterwards to make the paperwork match.

**Action.**
- Review the top 10 vendors with their buyer teams. For each, agree on one fix: a framework contract (outline agreement) for recurring needs, or a "no PO, no pay" rule communicated to the vendor.
- In SAP, report invoices whose document date is before the PO date (the same rule R1, run monthly) and send it to the buyer.

**Measure.** R1 cases per month for the top 10 vendors. Target: half within two quarters.

**Why first.** Small effort (a handful of conversations), visible result, and it closes an audit finding.

## Recommendation 2: cut payment blocks at the source

**Finding.** 22% of items have an invoice blocked for payment, and a blocked invoice is paid **18 days later** than a clean one. Packaging, the largest spend area (109,000 items), has **26%** blocked; Latex & Monomers 28%. Late payment risks early-payment discounts and supplier goodwill.

**Action.**
- Sample 100 blocked invoices in Packaging and classify the reason (price variance, quantity variance, missing goods receipt). The log shows that blocks happen; the reason codes in SAP (MIRO block reasons) say why.
- If price variance dominates: keep purchasing info records and contract prices current, and review the tolerance limits for invoice verification.
- For stable, high-volume materials, consider Evaluated Receipt Settlement (ERS): the goods receipt creates the invoice, so there is nothing to mismatch.

**Measure.** Share of invoices blocked, and median invoice-to-payment days, by spend area.

## Recommendation 3: get the order right the first time

**Finding.** 11% of items have their price or quantity changed after the order is created, adding **21 days** to the cycle. In Trading & End Products it is **23%** of items. 3,331 items had the price changed **after delivery** (€94 M), concentrated in a few vendors (one vendor has 437). Also, **81%** of orders have no purchase requisition, so the need is often not specified before ordering.

**Action.**
- For the vendors with most changes after delivery, move to price agreements (contracts, scheduling agreements) so the price is fixed before ordering.
- Lock price changes after goods receipt behind an approval (release strategy) so they become the exception.
- In Trading & End Products, check why quantities change: forecast changes or partial deliveries.

**Measure.** Share of items with a price or quantity change, and R5 cases per month.

## What works

- **Goods-receipt-based invoice verification** is never bypassed (rule R6: 0 cases). Extending it to more item types is a low-risk way to prevent "paid before receipt" (R3) and "paid without receipt" (R2).
- The **happy path** is fast where it is followed: 71 days order to payment, most of it the agreed payment term.

## Limits of this analysis

- The data is **anonymised** (vendor and user names are codes) and covers one year; recommendations name patterns, not people.
- Durations from invoice to payment include the **payment term**, which the log does not contain. Part of that time is a cash decision, not waste.
- Item value is the **order value**, not a loss. No financial loss can be measured from the log alone.
- Cases created late in 2018 were often still open when the log was extracted; durations are measured on paid items only.
- The normative model treats invoices after a payment as deviations; partial invoicing is legitimate, so the model is strict by design.
