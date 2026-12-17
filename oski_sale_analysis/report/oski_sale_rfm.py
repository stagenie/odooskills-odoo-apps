# -*- coding: utf-8 -*-
from odoo import fields, models

from .tools import AMOUNT_COMPANY, TODAY, create_view

SEGMENTS = [
    ("champions", "Champions"),
    ("loyal", "Loyal"),
    ("new", "New"),
    ("at_risk", "At Risk"),
    ("lost", "Lost"),
    ("other", "Other"),
]


class OskiSaleRfm(models.Model):
    _name = "oski.sale.rfm"
    _description = "RFM Analysis"
    _auto = False
    _order = "company_id, monetary desc"

    company_id = fields.Many2one("res.company", string="Company", readonly=True)
    partner_id = fields.Many2one("res.partner", string="Customer", readonly=True)
    currency_id = fields.Many2one("res.currency", string="Currency", readonly=True)
    last_order_date = fields.Datetime(string="Last Order", readonly=True)
    recency_days = fields.Integer(string="Recency (days)", readonly=True, aggregator="avg")
    frequency = fields.Integer(string="Orders", readonly=True)
    monetary = fields.Monetary(string="Untaxed Sales", readonly=True)
    r_score = fields.Integer(string="R", readonly=True, aggregator="avg")
    f_score = fields.Integer(string="F", readonly=True, aggregator="avg")
    m_score = fields.Integer(string="M", readonly=True, aggregator="avg")
    segment = fields.Selection(SEGMENTS, string="Segment", readonly=True)

    def _oski_query(self):
        return f"""
            WITH orders AS (
                SELECT s.id, s.company_id, p.commercial_partner_id AS partner_id,
                       s.date_order, SUM({AMOUNT_COMPANY}) AS amount
                FROM sale_order s
                JOIN res_partner p ON p.id = s.partner_id
                LEFT JOIN sale_order_line l ON l.order_id = s.id AND l.display_type IS NULL
                     AND NOT COALESCE(l.is_downpayment, FALSE)
                WHERE s.state = 'sale'
                GROUP BY s.id, s.company_id, p.commercial_partner_id, s.date_order
            ), customers AS (
                SELECT o.company_id, o.partner_id,
                       MAX(o.date_order) AS last_order_date,
                       ({TODAY} - MAX(o.date_order)::date) AS recency_days,
                       COUNT(*) AS frequency,
                       COALESCE(SUM(o.amount), 0) AS monetary
                FROM orders o
                GROUP BY o.company_id, o.partner_id
            ), scored AS (
                SELECT cu.*,
                       NTILE(5) OVER (PARTITION BY cu.company_id
                                      ORDER BY cu.recency_days DESC, cu.partner_id) AS r_score,
                       NTILE(5) OVER (PARTITION BY cu.company_id
                                      ORDER BY cu.frequency, cu.partner_id) AS f_score,
                       NTILE(5) OVER (PARTITION BY cu.company_id
                                      ORDER BY cu.monetary, cu.partner_id) AS m_score
                FROM customers cu
            )
            SELECT ROW_NUMBER() OVER (ORDER BY sc.company_id, sc.partner_id) AS id,
                   sc.company_id, sc.partner_id, c.currency_id, sc.last_order_date,
                   sc.recency_days, sc.frequency, sc.monetary,
                   sc.r_score, sc.f_score, sc.m_score,
                   CASE WHEN sc.r_score >= 4 AND sc.f_score >= 4 THEN 'champions'
                        WHEN sc.f_score >= 4 THEN 'loyal'
                        WHEN sc.r_score >= 4 AND sc.f_score <= 2 THEN 'new'
                        WHEN sc.r_score <= 2 AND sc.f_score >= 3 THEN 'at_risk'
                        WHEN sc.r_score <= 2 AND sc.f_score <= 2 THEN 'lost'
                        ELSE 'other' END AS segment
            FROM scored sc
            JOIN res_company c ON c.id = sc.company_id
        """

    def init(self):
        create_view(self.env.cr, self._table, self._oski_query())
