# -*- coding: utf-8 -*-
from odoo import fields, models


class StockMove(models.Model):
    _inherit = "stock.move"

    oski_customer_code = fields.Char(
        string="Customer Product Code", related="sale_line_id.oski_customer_code")
