# -*- coding: utf-8 -*-
from odoo import api, fields, models


class PurchaseOrderLine(models.Model):
    _inherit = "purchase.order.line"

    oski_line_number = fields.Integer(
        string="No.",
        compute="_compute_oski_line_number",
        store=True,
        help="Sequence number 1..n of the order's product lines. "
        "Sections, subsections and notes are not numbered (0).",
    )

    @api.depends(
        "order_id.order_line",
        "order_id.order_line.sequence",
        "display_type",
    )
    def _compute_oski_line_number(self):
        """Number the product lines of each order 1..n in display order."""
        for order in self.mapped("order_id"):
            counter = 0
            for line in order.order_line.sorted(
                key=lambda l: (l.sequence, l.id or 0)
            ):
                if not line.display_type:
                    counter += 1
                number = 0 if line.display_type else counter
                # Lines being computed must be assigned; others only when
                # the value really changes (avoids pointless writes).
                if line in self or line.oski_line_number != number:
                    line.oski_line_number = number
        for line in self.filtered(lambda l: not l.order_id):
            line.oski_line_number = 0
