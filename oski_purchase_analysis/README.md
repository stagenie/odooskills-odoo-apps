# OdooSkills - Purchase Analysis Pack

Five read-only analyses under **Purchase > Reporting**, for purchase managers.
Each one is a PostgreSQL view computed live on purchase orders, receipts and
vendor bills: no stored data, no cron, nothing to recompute. Changing a
setting takes effect at the next refresh.

## Analyses

| Menu | What it shows |
|---|---|
| Purchase ABC Analysis | Vendors and products ranked by untaxed purchases of confirmed orders over the last N months, with share, cumulative share and class A / B / C. |
| Purchase Price Variance | Each confirmed purchase line of the period with its unit price per reference unit of the product, the previous price of the same product, the variance in %, the period average price and the variance against it. |
| Vendor Lateness | Each validated receipt from a vendor against the expected arrival date of its purchase line: days late, received quantity, late quantity. |
| Purchase Three-Way Backlog | Confirmed purchase lines still to receive, received but not billed, or billed but not received, by age of the order (0-30, 31-60, 61-90, over 90 days). |
| Vendor Dependency | Per product category: main vendor, its share of the category's purchases over the period, number of vendors. |

Each analysis has a list, pivot and graph view and its own filters.

## Settings

Purchase > Configuration > Settings > Purchase Analysis Pack, per company:

- analysis period in months (default 12), used by ABC, price variance and
  vendor dependency;
- class A threshold, cumulative share in % (default 80);
- class B threshold (default 95).

## Rules

- Only confirmed purchase orders (state "Purchase Order" or "Locked") count.
  RFQs and cancelled orders are ignored. The period is measured on the confirmation
  date of the order.
- Amounts are untaxed (after discount), converted to the company currency with
  the rate stored on the order, as the standard Purchase Analysis does.
- ABC: vendors are the commercial entities (contacts of a company are merged).
  An item is class A when its cumulative share is at most the A threshold, B
  when at most the B threshold, otherwise C. The first item is always class A,
  even when it alone exceeds the threshold. Items whose total over the period
  is zero or negative are left out.
- Price variance: the unit price is the untaxed line amount divided by the
  quantity in the reference unit of the product, so a box of 12 bought 120.00
  gives 10.00 per unit. The previous price is the one of the previous
  confirmed line of the same product in the company (by confirmation date),
  looked up over the whole history: the first purchase of the period is
  compared with the last one before it.
  The variance is empty for the first purchase or when the previous price is
  zero. The period average is weighted by quantity. Prices and variances are
  never summed in groups: variances have no group total.
- Lateness: one row per validated receipt move from a vendor, so a line
  received in two receipts gives two rows, each judged on its own date.
  Days late = received date - expected arrival date of the line, in days,
  never negative. Returns to the vendor, returns of returns and cancelled
  moves are left out. The quantity is the quantity actually received
  (validated "No Backorder" for 6 of 10 gives 6; 12 received for 10 ordered
  gives 12), converted to the reference unit of the product.
- Backlog: to receive = ordered - received; received not billed = received -
  billed; billed not received = billed - received; each never negative and
  valued at the untaxed unit price of the line. Billed = quantity on posted
  vendor bills minus posted refunds: draft and cancelled bills do not count.
  Services and combo products have no receipt, so all three columns are 0 for
  them and they do not appear. Lines with nothing outstanding do not appear.
  The age counts from the confirmation date, or from the order date when the
  confirmation date is empty (imported orders).
- Dependency: categories whose purchases over the period are zero or
  negative are left out. On a tie, the vendor with the lowest id is the main
  vendor.
- Dates are compared with today's date in UTC.

## Access

Purchase managers only (group "Purchase / Administrator"). Each user sees the
rows of the companies selected in the company switcher.

## Limits

- Received quantities come from the purchase line (`qty_received`), as
  computed by Odoo. For lines received manually (no receipt), lateness shows
  nothing.
- Kits (Manufacturing BoM of type kit) bought as such: receipts carry the
  components, not the purchased product, so lateness ignores them.
- Multi-step receptions: lateness uses the first step (the move from the
  vendor), not the move into stock.
- Price variance compares prices across vendors and currencies once converted
  at the order rate; it does not explain the cause (vendor change, discount,
  rate).
- The backlog uses each order's stored rate, not today's rate.
- No forecast, no vendor rating, no budget.
- No export beyond the standard list / pivot export.

## What it does not do

- It does not change orders, receipts or bills: every analysis is read-only.
- It does not replace the standard Purchase Analysis report.

## Compatibility

Tested on Odoo 18.0, Community edition. Depends on `purchase_stock`.

## License

LGPL-3.
