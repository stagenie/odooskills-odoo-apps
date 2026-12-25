# OdooSkills - Sales Analysis Pack

Five read-only analyses under **Sales > Reporting**, for sales managers.
Each one is a PostgreSQL view computed live on the sales orders: no stored
data, no cron, nothing to recompute. Changing a setting takes effect at the
next refresh.

## Analyses

| Menu | What it shows |
|---|---|
| ABC Analysis | Products and customers ranked by untaxed sales of confirmed orders over the last N months, with share, cumulative share and class A / B / C. |
| RFM Analysis | Per customer: days since the last order (recency), number of orders (frequency), untaxed sales (monetary), a score 1-5 for each and a segment. |
| Dormant Customers | Customers with at least 3 confirmed orders whose silence exceeds the dormant factor times their usual interval between orders. |
| Sales Backlog | Lines of confirmed orders still to deliver or to invoice, by age of the order (0-30, 31-60, 61-90, over 90 days). |
| Quotation Conversion | Per salesperson and month of creation: quotations, confirmed, cancelled, conversion rate, average days to confirm, expired quotations. |

Each analysis has a list, pivot and graph view and filters per class,
segment or age bucket.

## Settings

Sales > Configuration > Settings > Sales Analysis Pack, per company:

- ABC period in months (default 12);
- class A threshold, cumulative share in % (default 80);
- class B threshold (default 95);
- dormant factor (default 2.0).

## Rules

- Only confirmed orders (state "Sales Order") count in ABC, RFM, dormant and
  backlog. Quotations and cancelled orders are ignored there.
- Amounts of ABC and RFM are untaxed, converted to the company currency with
  the rate stored on the order (as the standard Sales Analysis does). Backlog
  amounts stay in the currency of each order (group by currency to sum them).
- ABC: an item is class A when its cumulative share is at most the A
  threshold, B when at most the B threshold, otherwise C. The first item is
  always class A, even when it alone exceeds the threshold. Items whose
  total over the period is zero or negative are left out.
- RFM: customers are the commercial entities (contacts of a company are
  merged). RFM covers all confirmed orders, not only the ABC period. Scores
  are quintiles of the customers of the same company, from their rank:
  score = 1 + floor(5 x (rank - 1) / customers), recency reversed (most
  recent = 5). Equal values always get the same score, the lowest of their
  band: when most customers have a single order, they all score F = 1. With
  fewer than five customers the scores still compute but skip values, so the
  segments mean little. Segments: champions (R >= 4 and F >= 4), loyal
  (F >= 4), new (R >= 4 and F <= 2), at risk (R <= 2 and F >= 3), lost
  (R <= 2 and F <= 2), other.
- Dormant: average interval = (last order - first order) / (orders - 1);
  customers whose orders all fall at the same moment are never listed.
- Backlog: to deliver = ordered - delivered, never for services or combo
  products. Over-invoiced lines show 0 to invoice. Delivered quantities come from deliveries when Inventory is
  installed, otherwise from manual entry on the order line. Down payments are
  left out.
- Conversion: every quotation created in the month counts, cancelled ones
  included (a cancelled quotation is a lost one). The rate is shown per row
  only: group totals add up quotations and confirmed orders instead of
  averaging rates.
- Dates are compared with today's date in UTC.

## Access

Sales managers only (group "Sales / Administrator"). Each user sees the rows
of the companies selected in the company switcher.

## What it does not do

- No forecast, no target, no commission.
- No invoices or credit notes: the figures come from sales orders, not from
  accounting.
- No export beyond the standard list / pivot export.

## Compatibility

Tested on Odoo 20.0, Community edition. Depends on `sale_management`.

## License

LGPL-3.
