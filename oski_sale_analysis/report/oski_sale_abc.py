# -*- coding: utf-8 -*-
from odoo import fields, models

from .tools import AMOUNT_COMPANY, TODAY, create_view


class OskiSaleAbc(models.Model):
    _name = "oski.sale.abc"
    _description = "ABC Analysis"
    _auto = False
    _order = "company_id, dimension, amount desc"

    company_id = fields.Many2one("res.company", string="Company", readonly=True)
    dimension = fields.Selection(
        [("product", "Product"), ("customer", "Customer")], readonly=True)
    product_id = fields.Many2one("product.product", string="Product", readonly=True)
    partner_id = fields.Many2one("res.partner", string="Customer", readonly=True)
    currency_id = fields.Many2one("res.currency", string="Currency", readonly=True)
    amount = fields.Monetary(string="Untaxed Sales", readonly=True)
    share = fields.Float(string="Share (%)", readonly=True, digits=(16, 2))
    cumulative_share = fields.Float(
        string="Cumulative Share (%)", readonly=True, aggregator="max", digits=(16, 2))
    abc_class = fields.Selection(
        [("A", "A"), ("B", "B"), ("C", "C")], string="Class", readonly=True)

    def _oski_query(self):
        lines = f"""
            FROM sale_order_line l
            JOIN sale_order s ON s.id = l.order_id
            JOIN res_company c ON c.id = s.company_id
            JOIN res_partner p ON p.id = s.partner_id
            WHERE s.state = 'sale'
              AND l.display_type IS NULL
              AND NOT COALESCE(l.is_downpayment, FALSE)
              AND s.date_order >= ({TODAY} - make_interval(months => c.oski_sale_period_months))
        """
        return f"""
            WITH base AS (
                SELECT s.company_id, 'product'::varchar AS dimension,
                       l.product_id, NULL::integer AS partner_id,
                       SUM({AMOUNT_COMPANY}) AS amount
                {lines}
                  AND l.product_id IS NOT NULL
                GROUP BY s.company_id, l.product_id
                HAVING SUM({AMOUNT_COMPANY}) > 0
                UNION ALL
                SELECT s.company_id, 'customer'::varchar AS dimension,
                       NULL::integer AS product_id, p.commercial_partner_id AS partner_id,
                       SUM({AMOUNT_COMPANY}) AS amount
                {lines}
                GROUP BY s.company_id, p.commercial_partner_id
                HAVING SUM({AMOUNT_COMPANY}) > 0
            ), ranked AS (
                SELECT b.*,
                       SUM(b.amount) OVER w_all AS total,
                       SUM(b.amount) OVER w_cum AS cumulative,
                       ROW_NUMBER() OVER w_cum AS rank
                FROM base b
                WINDOW w_all AS (PARTITION BY b.company_id, b.dimension),
                       w_cum AS (PARTITION BY b.company_id, b.dimension
                                 ORDER BY b.amount DESC, COALESCE(b.product_id, b.partner_id)
                                 ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
            ), shares AS (
                SELECT r.*,
                       CASE WHEN r.total > 0 THEN r.amount * 100.0 / r.total ELSE 0 END AS share,
                       CASE WHEN r.total > 0 THEN r.cumulative * 100.0 / r.total ELSE 0 END AS cumulative_share
                FROM ranked r
            )
            SELECT sh.company_id::bigint * 10000000000
                   + CASE sh.dimension WHEN 'customer' THEN 5000000000 ELSE 0 END
                   + COALESCE(sh.product_id, sh.partner_id) AS id,
                   sh.company_id, sh.dimension, sh.product_id, sh.partner_id,
                   c.currency_id, sh.amount, sh.share, sh.cumulative_share,
                   CASE WHEN sh.rank = 1 OR sh.cumulative_share <= c.oski_sale_abc_a THEN 'A'
                        WHEN sh.cumulative_share <= c.oski_sale_abc_b THEN 'B'
                        ELSE 'C' END AS abc_class
            FROM shares sh
            JOIN res_company c ON c.id = sh.company_id
        """

    def init(self):
        create_view(self.env.cr, self._table, self._oski_query())
