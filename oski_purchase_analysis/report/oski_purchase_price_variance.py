# -*- coding: utf-8 -*-
from odoo import fields, models

from .tools import AMOUNT_COMPANY, CONFIRMED_LINES, PERIOD, create_view


class OskiPurchasePriceVariance(models.Model):
    _name = "oski.purchase.price.variance"
    _description = "Purchase Price Variance"
    _auto = False
    _order = "product_id, date_approve desc, id desc"

    company_id = fields.Many2one("res.company", string="Company", readonly=True)
    order_id = fields.Many2one("purchase.order", string="Purchase Order", readonly=True)
    purchase_line_id = fields.Many2one(
        "purchase.order.line", string="Purchase Order Line", readonly=True)
    partner_id = fields.Many2one("res.partner", string="Vendor", readonly=True)
    product_id = fields.Many2one("product.product", string="Product", readonly=True)
    uom_id = fields.Many2one("uom.uom", string="Reference Unit", readonly=True)
    date_approve = fields.Datetime(string="Confirmation Date", readonly=True)
    currency_id = fields.Many2one("res.currency", string="Currency", readonly=True)
    quantity = fields.Float(
        string="Quantity (Reference Unit)", readonly=True,
        help="Ordered quantity converted to the reference unit of the product.")
    amount = fields.Monetary(string="Untaxed Purchases", readonly=True)
    unit_price = fields.Monetary(
        string="Unit Price (Reference Unit)", readonly=True, aggregator="avg",
        help="Untaxed line amount in company currency divided by the quantity "
             "in the reference unit of the product.")
    previous_price = fields.Monetary(
        string="Previous Unit Price", readonly=True, aggregator=False,
        help="Unit price of the previous confirmed purchase of the same product.")
    variance_pct = fields.Float(
        string="Variance vs Previous (%)", readonly=True, aggregator=False, digits=(16, 2))
    period_avg_price = fields.Monetary(
        string="Period Average Unit Price", readonly=True, aggregator=False,
        help="Quantity-weighted average unit price of the product over the period.")
    variance_avg_pct = fields.Float(
        string="Variance vs Average (%)", readonly=True, aggregator=False, digits=(16, 2))

    def _oski_query(self):
        return f"""
            WITH lines AS (
                SELECT l.id, o.company_id, l.order_id, l.id AS purchase_line_id,
                       p.commercial_partner_id AS partner_id, l.product_id, t.uom_id,
                       o.date_approve, c.currency_id,
                       l.product_uom_qty AS quantity,
                       {AMOUNT_COMPANY} AS amount,
                       {AMOUNT_COMPANY} / l.product_uom_qty AS unit_price,
                       {PERIOD} AS in_period
                {CONFIRMED_LINES}
                  AND o.date_approve IS NOT NULL
                  AND l.product_uom_qty > 0
            ), history AS (
                -- previous price over the whole history, so that the first line
                -- of the period still gets the price paid before the period
                SELECT li.*,
                       LAG(li.unit_price) OVER (
                           PARTITION BY li.company_id, li.product_id
                           ORDER BY li.date_approve, li.id) AS previous_price
                FROM lines li
            ), windowed AS (
                SELECT h.id, h.company_id, h.order_id, h.purchase_line_id, h.partner_id,
                       h.product_id, h.uom_id, h.date_approve, h.currency_id, h.quantity,
                       h.amount, h.unit_price, h.previous_price,
                       SUM(h.amount) OVER w_product / SUM(h.quantity) OVER w_product
                           AS period_avg_price
                FROM history h
                WHERE h.in_period
                WINDOW w_product AS (PARTITION BY h.company_id, h.product_id)
            )
            SELECT w.*,
                   CASE WHEN w.previous_price IS NULL OR w.previous_price = 0 THEN NULL
                        ELSE (w.unit_price - w.previous_price) * 100.0 / w.previous_price
                   END AS variance_pct,
                   CASE WHEN w.period_avg_price = 0 THEN NULL
                        ELSE (w.unit_price - w.period_avg_price) * 100.0 / w.period_avg_price
                   END AS variance_avg_pct
            FROM windowed w
        """

    def init(self):
        create_view(self.env.cr, self._table, self._oski_query())
