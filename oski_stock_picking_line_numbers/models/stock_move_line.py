# -*- coding: utf-8 -*-
from odoo import fields, models


class StockMoveLine(models.Model):
    _inherit = "stock.move.line"

    # Lot / serial / package lines of a move share the number of their move.
    oski_line_number = fields.Integer(
        string="No.",
        related="move_id.oski_line_number",
        help="Number of the transfer line (stock move) this detailed line belongs to.",
    )
