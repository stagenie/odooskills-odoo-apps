# Valued Delivery Slip (oski_delivery_slip_valued)

Prints unit price, discount, subtotal and order totals (untaxed, taxes, total) on customer delivery slips, based on the linked sale order lines.
Quantities are the delivered quantities of the slip, amounts are in the currency of the sale order.
Setting: Settings > General Settings > Valued Delivery Slips (per company default); each customer can override it on the Sales & Purchase tab (Delivery Slip Prices).
Price columns appear on the move table (not done), the move-line table (done) and the remaining-quantities table. Lines without a sale line print empty price cells and are ignored in totals.
Kit components (manufacturing kits) are listed without prices: a move whose product differs from the product of its sale line is not valued and stays out of the totals.

Limits: valuation applies to outgoing deliveries only (receipts, internal transfers and returns are never valued). Unit price and discount of a done row are left empty when the grouped moves carry different ones; the subtotal is always printed.
