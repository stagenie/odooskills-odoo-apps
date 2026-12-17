# -*- coding: utf-8 -*-
from odoo import fields, models

from .tools import TODAY, create_view

BUCKETS = [("0-30", "0-30 days"), ("31-60", "31-60 days"),
           ("61-90", "61-90 days"), ("90+", "Over 90 days")]


class OskiSaleBacklog(models.Model):
    _name = "oski.sale.backlog"
    _description = "Sales Backlog"
    _auto = False
    _order = "age_days desc, order_id, id"

    company_id = fields.Many2one("res.company", string="Company", readonly=True)
    order_id = fields.Many2one("sale.order", string="Order", readonly=True)
    order_line_id = fields.Many2one("sale.order.line", string="Order Line", readonly=True)
    partner_id = fields.Many2one("res.partner", string="Customer", readonly=True)
    user_id = fields.Many2one("res.users", string="Salesperson", readonly=True)
    product_id = fields.Many2one("product.product", string="Product", readonly=True)
    date_order = fields.Datetime(string="Order Date", readonly=True)
    product_uom_qty = fields.Float(string="Ordered", readonly=True)
    qty_to_deliver = fields.Float(string="To Deliver", readonly=True)
    qty_to_invoice = fields.Float(string="To Invoice", readonly=True)
    currency_id = fields.Many2one("res.currency", string="Currency", readonly=True)
    amount_to_invoice = fields.Monetary(
        string="Untaxed Amount To Invoice", readonly=True,
        help="In the currency of the order.")
    age_days = fields.Integer(string="Age (days)", readonly=True, aggregator="avg")
    age_bucket = fields.Selection(BUCKETS, string="Age", readonly=True)

    def _oski_query(self):
        return f"""
            WITH lines AS (
                SELECT l.id, s.company_id, s.id AS order_id, l.id AS order_line_id,
                       s.partner_id, s.user_id, l.product_id, s.date_order,
                       l.product_uom_qty,
                       CASE WHEN t.type IN ('service', 'combo') THEN 0
                            ELSE GREATEST(l.product_uom_qty - COALESCE(l.qty_delivered, 0), 0)
                       END AS qty_to_deliver,
                       GREATEST(COALESCE(l.qty_to_invoice, 0), 0) AS qty_to_invoice,
                       l.currency_id,
                       GREATEST(COALESCE(l.untaxed_amount_to_invoice, 0), 0) AS amount_to_invoice,
                       ({TODAY} - s.date_order::date) AS age_days
                FROM sale_order_line l
                JOIN sale_order s ON s.id = l.order_id
                JOIN product_product pp ON pp.id = l.product_id
                JOIN product_template t ON t.id = pp.product_tmpl_id
                WHERE s.state = 'sale'
                  AND l.display_type IS NULL
                  AND NOT COALESCE(l.is_downpayment, FALSE)
            )
            SELECT li.*,
                   CASE WHEN li.age_days <= 30 THEN '0-30'
                        WHEN li.age_days <= 60 THEN '31-60'
                        WHEN li.age_days <= 90 THEN '61-90'
                        ELSE '90+' END AS age_bucket
            FROM lines li
            WHERE li.qty_to_deliver > 0 OR li.qty_to_invoice > 0
        """

    def init(self):
        create_view(self.env.cr, self._table, self._oski_query())
