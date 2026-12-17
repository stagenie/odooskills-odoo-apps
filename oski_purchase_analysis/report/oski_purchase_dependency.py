# -*- coding: utf-8 -*-
from odoo import fields, models

from .tools import AMOUNT_COMPANY, CONFIRMED_LINES, PERIOD, create_view


class OskiPurchaseDependency(models.Model):
    _name = "oski.purchase.dependency"
    _description = "Vendor Dependency"
    _auto = False
    _order = "top_share desc, amount desc, id"

    company_id = fields.Many2one("res.company", string="Company", readonly=True)
    categ_id = fields.Many2one("product.category", string="Product Category", readonly=True)
    top_partner_id = fields.Many2one("res.partner", string="Main Vendor", readonly=True)
    top_amount = fields.Monetary(string="Main Vendor Purchases", readonly=True)
    top_share = fields.Float(
        string="Main Vendor Share (%)", readonly=True, aggregator=False, digits=(16, 2))
    vendor_count = fields.Integer(string="Vendors", readonly=True, aggregator=False)
    currency_id = fields.Many2one("res.currency", string="Currency", readonly=True)
    amount = fields.Monetary(string="Untaxed Purchases", readonly=True)

    def _oski_query(self):
        return f"""
            WITH per_vendor AS (
                SELECT o.company_id, t.categ_id, p.commercial_partner_id AS partner_id,
                       SUM({AMOUNT_COMPANY}) AS amount
                {CONFIRMED_LINES}
                  AND {PERIOD}
                GROUP BY o.company_id, t.categ_id, p.commercial_partner_id
                HAVING SUM({AMOUNT_COMPANY}) > 0
            ), ranked AS (
                SELECT v.*,
                       ROW_NUMBER() OVER (PARTITION BY v.company_id, v.categ_id
                                          ORDER BY v.amount DESC, v.partner_id) AS rank,
                       SUM(v.amount) OVER (PARTITION BY v.company_id, v.categ_id) AS total,
                       COUNT(*) OVER (PARTITION BY v.company_id, v.categ_id) AS vendor_count
                FROM per_vendor v
            )
            SELECT r.company_id::bigint * 10000000000 + COALESCE(r.categ_id, 0) AS id,
                   r.company_id, r.categ_id, r.partner_id AS top_partner_id,
                   r.amount AS top_amount,
                   r.amount * 100.0 / r.total AS top_share,
                   r.vendor_count, c.currency_id, r.total AS amount
            FROM ranked r
            JOIN res_company c ON c.id = r.company_id
            WHERE r.rank = 1
        """

    def init(self):
        create_view(self.env.cr, self._table, self._oski_query())
