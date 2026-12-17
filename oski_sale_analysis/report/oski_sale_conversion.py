# -*- coding: utf-8 -*-
from odoo import fields, models

from .tools import TODAY, create_view


class OskiSaleConversion(models.Model):
    _name = "oski.sale.conversion"
    _description = "Quotation Conversion"
    _auto = False
    _order = "month desc, company_id, user_id"

    company_id = fields.Many2one("res.company", string="Company", readonly=True)
    user_id = fields.Many2one("res.users", string="Salesperson", readonly=True)
    month = fields.Date(string="Month", readonly=True)
    quotations = fields.Integer(
        string="Quotations", readonly=True,
        help="Every quotation created in the month, cancelled ones included.")
    confirmed = fields.Integer(string="Confirmed", readonly=True)
    cancelled = fields.Integer(string="Cancelled", readonly=True)
    rate = fields.Float(
        string="Conversion Rate (%)", readonly=True, aggregator=False, digits=(16, 2),
        help="Confirmed / quotations of the row. Not summed nor averaged in groups: "
             "compare the Confirmed and Quotations totals instead.")
    avg_days_to_confirm = fields.Float(
        string="Average Days To Confirm", readonly=True, aggregator=False, digits=(16, 1))
    expired = fields.Integer(
        string="Expired", readonly=True,
        help="Quotations still in draft or sent whose expiration date is past.")

    def _oski_query(self):
        return f"""
            SELECT ROW_NUMBER() OVER (ORDER BY s.company_id, s.user_id,
                                      date_trunc('month', s.create_date)) AS id,
                   s.company_id, s.user_id,
                   date_trunc('month', s.create_date)::date AS month,
                   COUNT(*) AS quotations,
                   COUNT(*) FILTER (WHERE s.state = 'sale') AS confirmed,
                   COUNT(*) FILTER (WHERE s.state = 'cancel') AS cancelled,
                   COUNT(*) FILTER (WHERE s.state = 'sale') * 100.0 / COUNT(*) AS rate,
                   AVG(EXTRACT(EPOCH FROM s.date_order - s.create_date) / 86400.0)
                       FILTER (WHERE s.state = 'sale') AS avg_days_to_confirm,
                   COUNT(*) FILTER (WHERE s.state IN ('draft', 'sent')
                                    AND s.validity_date < {TODAY}) AS expired
            FROM sale_order s
            GROUP BY s.company_id, s.user_id, date_trunc('month', s.create_date)
        """

    def init(self):
        create_view(self.env.cr, self._table, self._oski_query())
