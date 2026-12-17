# -*- coding: utf-8 -*-
from odoo import fields, models

from .tools import AMOUNT_COMPANY, CONFIRMED_LINES, PERIOD, create_view


class OskiPurchaseAbc(models.Model):
    _name = "oski.purchase.abc"
    _description = "Purchase ABC Analysis"
    _auto = False
    _order = "company_id, dimension, amount desc"

    company_id = fields.Many2one("res.company", string="Company", readonly=True)
    dimension = fields.Selection(
        [("vendor", "Vendor"), ("product", "Product")], readonly=True)
    partner_id = fields.Many2one("res.partner", string="Vendor", readonly=True)
    product_id = fields.Many2one("product.product", string="Product", readonly=True)
    currency_id = fields.Many2one("res.currency", string="Currency", readonly=True)
    amount = fields.Monetary(string="Untaxed Purchases", readonly=True)
    share = fields.Float(string="Share (%)", readonly=True, digits=(16, 2), aggregator="sum")
    cumulative_share = fields.Float(
        string="Cumulative Share (%)", readonly=True, aggregator="max", digits=(16, 2))
    abc_class = fields.Selection(
        [("A", "A"), ("B", "B"), ("C", "C")], string="Class", readonly=True)

    def _oski_query(self):
        return f"""
            WITH base AS (
                SELECT o.company_id, 'vendor'::varchar AS dimension,
                       p.commercial_partner_id AS partner_id, NULL::integer AS product_id,
                       SUM({AMOUNT_COMPANY}) AS amount
                {CONFIRMED_LINES}
                  AND {PERIOD}
                GROUP BY o.company_id, p.commercial_partner_id
                HAVING SUM({AMOUNT_COMPANY}) > 0
                UNION ALL
                SELECT o.company_id, 'product'::varchar AS dimension,
                       NULL::integer AS partner_id, l.product_id,
                       SUM({AMOUNT_COMPANY}) AS amount
                {CONFIRMED_LINES}
                  AND {PERIOD}
                GROUP BY o.company_id, l.product_id
                HAVING SUM({AMOUNT_COMPANY}) > 0
            ), ranked AS (
                SELECT b.*,
                       SUM(b.amount) OVER w_all AS total,
                       SUM(b.amount) OVER w_cum AS cumulative,
                       ROW_NUMBER() OVER w_cum AS rank
                FROM base b
                WINDOW w_all AS (PARTITION BY b.company_id, b.dimension),
                       w_cum AS (PARTITION BY b.company_id, b.dimension
                                 ORDER BY b.amount DESC, COALESCE(b.partner_id, b.product_id)
                                 ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
            ), shares AS (
                SELECT r.*,
                       r.amount * 100.0 / r.total AS share,
                       r.cumulative * 100.0 / r.total AS cumulative_share
                FROM ranked r
            )
            SELECT sh.company_id::bigint * 10000000000
                   + CASE sh.dimension WHEN 'product' THEN 5000000000 ELSE 0 END
                   + COALESCE(sh.partner_id, sh.product_id) AS id,
                   sh.company_id, sh.dimension, sh.partner_id, sh.product_id,
                   c.currency_id, sh.amount, sh.share, sh.cumulative_share,
                   CASE WHEN sh.rank = 1 OR sh.cumulative_share <= c.oski_purchase_abc_a THEN 'A'
                        WHEN sh.cumulative_share <= c.oski_purchase_abc_b THEN 'B'
                        ELSE 'C' END AS abc_class
            FROM shares sh
            JOIN res_company c ON c.id = sh.company_id
        """

    def init(self):
        create_view(self.env.cr, self._table, self._oski_query())
