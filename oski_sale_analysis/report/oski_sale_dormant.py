# -*- coding: utf-8 -*-
from odoo import fields, models

from .tools import TODAY, create_view


class OskiSaleDormant(models.Model):
    _name = "oski.sale.dormant"
    _description = "Dormant Customers"
    _auto = False
    _order = "ratio desc"

    company_id = fields.Many2one("res.company", string="Company", readonly=True)
    partner_id = fields.Many2one("res.partner", string="Customer", readonly=True)
    order_count = fields.Integer(string="Orders", readonly=True)
    last_order_date = fields.Datetime(string="Last Order", readonly=True)
    avg_interval_days = fields.Float(
        string="Average Interval (days)", readonly=True, aggregator="avg", digits=(16, 1))
    days_since_last = fields.Integer(
        string="Days Since Last Order", readonly=True, aggregator="avg")
    ratio = fields.Float(
        string="Ratio", readonly=True, aggregator="avg", digits=(16, 2),
        help="Days since the last order divided by the average interval between orders.")

    def _oski_query(self):
        return f"""
            WITH customers AS (
                SELECT s.company_id, p.commercial_partner_id AS partner_id,
                       COUNT(*) AS order_count,
                       MAX(s.date_order) AS last_order_date,
                       EXTRACT(EPOCH FROM MAX(s.date_order) - MIN(s.date_order))
                           / 86400.0 / (COUNT(*) - 1) AS avg_interval_days,
                       ({TODAY} - MAX(s.date_order)::date) AS days_since_last
                FROM sale_order s
                JOIN res_partner p ON p.id = s.partner_id
                WHERE s.state = 'sale'
                GROUP BY s.company_id, p.commercial_partner_id
                HAVING COUNT(*) >= 3
            )
            SELECT cu.company_id::bigint * 10000000000 + cu.partner_id AS id,
                   cu.company_id, cu.partner_id, cu.order_count, cu.last_order_date,
                   cu.avg_interval_days, cu.days_since_last,
                   cu.days_since_last / NULLIF(cu.avg_interval_days, 0) AS ratio
            FROM customers cu
            JOIN res_company c ON c.id = cu.company_id
            WHERE cu.avg_interval_days > 0
              AND cu.days_since_last > c.oski_sale_dormant_factor * cu.avg_interval_days
        """

    def init(self):
        create_view(self.env.cr, self._table, self._oski_query())
