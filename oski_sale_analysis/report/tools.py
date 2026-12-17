# -*- coding: utf-8 -*-
"""Shared SQL helpers for the analysis views."""
from odoo import tools
from odoo.tools import SQL

# Dates are stored in UTC: compare them with today's date in UTC, not with
# CURRENT_DATE, which follows the server's session time zone.
TODAY = "(NOW() AT TIME ZONE 'UTC')::date"

# Untaxed line amount converted to the order's company currency, as the core
# sale.report does it (sale_order.currency_rate = order currency per company
# currency unit; 0 or empty means 1).
AMOUNT_COMPANY = (
    "l.price_subtotal / CASE COALESCE(s.currency_rate, 0) "
    "WHEN 0 THEN 1.0 ELSE s.currency_rate END"
)


def create_view(cr, table, query):
    tools.drop_view_if_exists(cr, table)
    cr.execute(SQL("CREATE OR REPLACE VIEW %s AS (%s)", SQL.identifier(table), SQL(query)))
