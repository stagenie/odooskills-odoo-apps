# -*- coding: utf-8 -*-
from odoo import fields, models

from .tools import AMOUNT_COMPANY, CONFIRMED_LINES, TODAY, create_view

BUCKETS = [("0-30", "0-30 days"), ("31-60", "31-60 days"),
           ("61-90", "61-90 days"), ("90+", "Over 90 days")]


class OskiPurchaseBacklog(models.Model):
    _name = "oski.purchase.backlog"
    _description = "Purchase Three-Way Backlog"
    _auto = False
    _order = "age_days desc, order_id, id"

    company_id = fields.Many2one("res.company", string="Company", readonly=True)
    order_id = fields.Many2one("purchase.order", string="Purchase Order", readonly=True)
    purchase_line_id = fields.Many2one(
        "purchase.order.line", string="Purchase Order Line", readonly=True)
    partner_id = fields.Many2one("res.partner", string="Vendor", readonly=True)
    user_id = fields.Many2one("res.users", string="Buyer", readonly=True)
    product_id = fields.Many2one("product.product", string="Product", readonly=True)
    product_uom_id = fields.Many2one("uom.uom", string="Unit", readonly=True)
    date_approve = fields.Datetime(string="Confirmation Date", readonly=True)
    product_qty = fields.Float(string="Ordered", readonly=True)
    qty_received = fields.Float(string="Received", readonly=True)
    qty_billed = fields.Float(
        string="Billed (Posted)", readonly=True,
        help="Quantity on posted vendor bills minus posted refunds. Draft bills are ignored.")
    currency_id = fields.Many2one("res.currency", string="Currency", readonly=True)
    to_receive_amount = fields.Monetary(
        string="To Receive", readonly=True,
        help="(Ordered - received) x untaxed unit price, in company currency.")
    received_not_billed_amount = fields.Monetary(
        string="Received Not Billed", readonly=True,
        help="(Received - billed) x untaxed unit price, in company currency.")
    billed_not_received_amount = fields.Monetary(
        string="Billed Not Received", readonly=True,
        help="(Billed - received) x untaxed unit price, in company currency.")
    age_days = fields.Integer(string="Age (days)", readonly=True, aggregator="avg")
    age_bucket = fields.Selection(BUCKETS, string="Age", readonly=True)

    def _oski_query(self):
        # qty_received is in the unit of the line (purchase_stock converts the
        # moves into it). Billed quantities are converted to the same unit.
        # Odoo 18: factor = units of this UoM per reference unit of the
        # category, so qty_to = qty_from * to.factor / from.factor
        # (uom/models/uom_uom.py:234-236); no conversion across categories.
        # Units of different categories cannot meet here: core refuses such
        # conversions (uom/models/uom_uom.py:223-227), the guard is defensive.
        return f"""
            WITH billed AS (
                SELECT aml.purchase_line_id,
                       SUM(CASE am.move_type WHEN 'in_refund' THEN -1 ELSE 1 END
                           * aml.quantity
                           * CASE WHEN bu.id IS NULL OR lu.id IS NULL OR bu.factor = 0
                                       OR bu.category_id != lu.category_id
                                  THEN 1 ELSE lu.factor / bu.factor END) AS qty
                FROM account_move_line aml
                JOIN account_move am ON am.id = aml.move_id
                JOIN purchase_order_line pl ON pl.id = aml.purchase_line_id
                LEFT JOIN uom_uom bu ON bu.id = aml.product_uom_id
                LEFT JOIN uom_uom lu ON lu.id = pl.product_uom
                WHERE am.state = 'posted'
                  AND am.move_type IN ('in_invoice', 'in_refund')
                GROUP BY aml.purchase_line_id
            ), lines AS (
                SELECT l.id, o.company_id, l.order_id, l.id AS purchase_line_id,
                       p.commercial_partner_id AS partner_id, o.user_id, l.product_id,
                       l.product_uom AS product_uom_id, COALESCE(o.date_approve, o.date_order) AS date_approve,
                       c.currency_id,
                       l.product_qty,
                       COALESCE(l.qty_received, 0) AS qty_received,
                       COALESCE((SELECT b.qty FROM billed b
                                 WHERE b.purchase_line_id = l.id), 0) AS qty_billed,
                       t.type IN ('service', 'combo') AS no_receipt,
                       {AMOUNT_COMPANY} / l.product_qty AS unit_price,
                       ({TODAY} - COALESCE(o.date_approve, o.date_order)::date) AS age_days
                {CONFIRMED_LINES}
                  AND l.product_qty > 0
            ), amounts AS (
                SELECT li.id, li.company_id, li.order_id, li.purchase_line_id, li.partner_id,
                       li.user_id, li.product_id, li.product_uom_id, li.date_approve,
                       li.currency_id, li.product_qty, li.qty_received, li.qty_billed,
                       li.age_days,
                       CASE WHEN li.no_receipt THEN 0
                            ELSE GREATEST(li.product_qty - li.qty_received, 0) END AS qty_to_receive,
                       CASE WHEN li.no_receipt THEN 0
                            ELSE GREATEST(li.qty_received - li.qty_billed, 0) END AS qty_received_not_billed,
                       CASE WHEN li.no_receipt THEN 0
                            ELSE GREATEST(li.qty_billed - li.qty_received, 0) END AS qty_billed_not_received,
                       li.unit_price
                FROM lines li
            )
            SELECT a.id, a.company_id, a.order_id, a.purchase_line_id, a.partner_id,
                   a.user_id, a.product_id, a.product_uom_id, a.date_approve, a.currency_id,
                   a.product_qty, a.qty_received, a.qty_billed, a.age_days,
                   a.qty_to_receive * a.unit_price AS to_receive_amount,
                   a.qty_received_not_billed * a.unit_price AS received_not_billed_amount,
                   a.qty_billed_not_received * a.unit_price AS billed_not_received_amount,
                   CASE WHEN a.age_days <= 30 THEN '0-30'
                        WHEN a.age_days <= 60 THEN '31-60'
                        WHEN a.age_days <= 90 THEN '61-90'
                        ELSE '90+' END AS age_bucket
            FROM amounts a
            WHERE a.qty_to_receive > 0 OR a.qty_received_not_billed > 0
               OR a.qty_billed_not_received > 0
        """

    def init(self):
        create_view(self.env.cr, self._table, self._oski_query())
