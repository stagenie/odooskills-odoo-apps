# -*- coding: utf-8 -*-
from odoo import api, fields, models


class StockMove(models.Model):
    _inherit = "stock.move"

    oski_customer_code = fields.Char(
        string="Customer Product Code", compute="_compute_oski_customer_code",
        compute_sudo=True)

    @api.depends("product_id", "sale_line_id.product_id",
                 "sale_line_id.oski_customer_code")
    def _compute_oski_customer_code(self):
        # A kit's component moves point to the kit's sale line: the code
        # belongs to the kit, not to the components.
        for move in self:
            line = move.sale_line_id
            move.oski_customer_code = (
                line.oski_customer_code
                if line and move.product_id == line.product_id else False)
