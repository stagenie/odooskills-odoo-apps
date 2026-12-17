# -*- coding: utf-8 -*-
"""Shared SQL helpers for the purchase analysis views."""
from odoo import tools
from odoo.tools import SQL

# Dates are stored in UTC: compare them with today's date in UTC, not with
# CURRENT_DATE, which follows the server's session time zone.
TODAY = "(NOW() AT TIME ZONE 'UTC')::date"

# Untaxed line amount converted to the company currency, as the core
# purchase.report does it (purchase_order.currency_rate = order currency per
# company currency unit; 0 or empty means 1).
AMOUNT_COMPANY = "l.price_subtotal / COALESCE(NULLIF(o.currency_rate, 0), 1.0)"

# Confirmed purchase order lines carrying a product, with their order, company,
# vendor and product template. Odoo 18 locks orders in state "done"
# (purchase/models/purchase_order.py:104): they count as confirmed.
CONFIRMED_LINES = """
    FROM purchase_order_line l
    JOIN purchase_order o ON o.id = l.order_id
    JOIN res_company c ON c.id = o.company_id
    JOIN res_partner p ON p.id = o.partner_id
    JOIN product_product pp ON pp.id = l.product_id
    JOIN product_template t ON t.id = pp.product_tmpl_id
    WHERE o.state IN ('purchase', 'done')
      AND l.display_type IS NULL
      AND NOT COALESCE(l.is_downpayment, FALSE)
"""

# Restriction to the analysis period of the company (confirmation date).
PERIOD = f"o.date_approve >= ({TODAY} - make_interval(months => c.oski_purchase_period_months))"


def create_view(cr, table, query):
    tools.drop_view_if_exists(cr, table)
    cr.execute(SQL("CREATE OR REPLACE VIEW %s AS (%s)", SQL.identifier(table), SQL(query)))
