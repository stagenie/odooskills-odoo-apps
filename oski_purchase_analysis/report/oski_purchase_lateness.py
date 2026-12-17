# -*- coding: utf-8 -*-
from odoo import fields, models

from .tools import create_view


class OskiPurchaseLateness(models.Model):
    _name = "oski.purchase.lateness"
    _description = "Vendor Lateness"
    _auto = False
    _order = "date_done desc, id desc"

    company_id = fields.Many2one("res.company", string="Company", readonly=True)
    move_id = fields.Many2one("stock.move", string="Stock Move", readonly=True)
    picking_id = fields.Many2one("stock.picking", string="Receipt", readonly=True)
    order_id = fields.Many2one("purchase.order", string="Purchase Order", readonly=True)
    purchase_line_id = fields.Many2one(
        "purchase.order.line", string="Purchase Order Line", readonly=True)
    partner_id = fields.Many2one("res.partner", string="Vendor", readonly=True)
    product_id = fields.Many2one("product.product", string="Product", readonly=True)
    uom_id = fields.Many2one("uom.uom", string="Reference Unit", readonly=True)
    date_planned = fields.Datetime(string="Expected Arrival", readonly=True)
    date_done = fields.Datetime(string="Date Received", readonly=True)
    days_late = fields.Integer(string="Days Late", readonly=True, aggregator="avg")
    is_late = fields.Boolean(string="Late", readonly=True)
    quantity = fields.Float(
        string="Received Quantity", readonly=True, aggregator="sum",
        help="Quantity of the receipt in the reference unit of the product.")
    late_quantity = fields.Float(string="Late Quantity", readonly=True, aggregator="sum")

    def _oski_query(self):
        # Done receipts from a vendor linked to a purchase line. Returns to the
        # vendor (destination = vendor) and returns of returns (origin move set)
        # are left out, so are cancelled moves (state done only). The quantity is
        # the quantity actually received (move "quantity", in the move unit),
        # converted to the reference unit of the product: the demand
        # (product_qty) would overstate "No Backorder" and understate over-receipts.
        # Odoo 18: factor = units of this UoM per reference unit of the
        # category, so qty_to = qty_from * to.factor / from.factor
        # (uom/models/uom_uom.py:234-236).
        # Units of different categories cannot meet here: core refuses such
        # conversions (uom/models/uom_uom.py:223-227), the guard is defensive.
        return """
            WITH moves AS (
                SELECT m.id, m.company_id, m.id AS move_id, m.picking_id,
                       l.order_id, l.id AS purchase_line_id,
                       p.commercial_partner_id AS partner_id, m.product_id, t.uom_id,
                       l.date_planned, m.date AS date_done,
                       GREATEST(0, m.date::date - l.date_planned::date) AS days_late,
                       m.quantity
                           * CASE WHEN mu.id IS NULL OR pu.id IS NULL OR mu.factor = 0
                                       OR mu.category_id != pu.category_id
                                  THEN 1 ELSE pu.factor / mu.factor END AS quantity
                FROM stock_move m
                JOIN purchase_order_line l ON l.id = m.purchase_line_id
                JOIN purchase_order o ON o.id = l.order_id
                JOIN res_partner p ON p.id = o.partner_id
                JOIN product_product pp ON pp.id = m.product_id
                JOIN product_template t ON t.id = pp.product_tmpl_id
                JOIN stock_location src ON src.id = m.location_id
                JOIN stock_location dest ON dest.id = m.location_dest_id
                LEFT JOIN uom_uom mu ON mu.id = m.product_uom
                LEFT JOIN uom_uom pu ON pu.id = t.uom_id
                WHERE m.state = 'done'
                  AND m.product_id = l.product_id
                  AND src.usage = 'supplier'
                  AND dest.usage != 'supplier'
                  AND m.origin_returned_move_id IS NULL
                  AND l.date_planned IS NOT NULL
            )
            SELECT mv.*,
                   mv.days_late > 0 AS is_late,
                   CASE WHEN mv.days_late > 0 THEN mv.quantity ELSE 0 END AS late_quantity
            FROM moves mv
        """

    def init(self):
        create_view(self.env.cr, self._table, self._oski_query())
