# -*- coding: utf-8 -*-
from odoo import api, fields, models


class PurchaseOrder(models.Model):
    _inherit = "purchase.order"

    oski_total_weight = fields.Float(
        string="Total Weight",
        compute="_compute_oski_totals",
        digits="Stock Weight",
        help="Weight of the physical goods of the order, in the unit chosen in the settings.",
    )
    oski_total_volume = fields.Float(
        string="Total Volume",
        compute="_compute_oski_totals",
        digits="Volume",
        help="Volume of the physical goods of the order, in the unit chosen in the settings.",
    )
    oski_weight_uom_name = fields.Char(
        string="Weight Unit", compute="_compute_oski_uom_names")
    oski_volume_uom_name = fields.Char(
        string="Volume Unit", compute="_compute_oski_uom_names")

    @api.depends(
        "order_line.product_id",
        "order_line.product_uom_id",
        "order_line.product_qty",
        "order_line.display_type",
        "order_line.product_id.weight",
        "order_line.product_id.volume",
    )
    def _compute_oski_totals(self):
        for order in self:
            weight = volume = 0.0
            for line in order.order_line:
                product = line.product_id
                if line.display_type or not product or product.type != "consu":
                    continue
                qty = line.product_qty
                if line.product_uom_id and product.uom_id and line.product_uom_id != product.uom_id:
                    qty = line.product_uom_id._compute_quantity(
                        qty, product.uom_id, round=False, raise_if_failure=False)
                weight += qty * product.weight
                volume += qty * product.volume
            order.oski_total_weight = weight
            order.oski_total_volume = volume

    def _compute_oski_uom_names(self):
        template = self.env["product.template"]
        weight_name = template._get_weight_uom_name_from_ir_config_parameter()
        volume_name = template._get_volume_uom_name_from_ir_config_parameter()
        for order in self:
            order.oski_weight_uom_name = weight_name
            order.oski_volume_uom_name = volume_name
