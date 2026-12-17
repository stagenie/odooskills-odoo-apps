# -*- coding: utf-8 -*-
from odoo import api, fields, models


class AccountMoveLine(models.Model):
    _inherit = "account.move.line"

    oski_line_number = fields.Integer(
        string="No.",
        compute="_compute_oski_line_number",
        help="Number 1..n of the product lines of the invoice, in display order. "
        "Sections, subsections, notes and technical lines are not numbered (0).",
    )

    @api.depends(
        "move_id",
        "move_id.move_type",
        "move_id.invoice_line_ids",
        "move_id.invoice_line_ids.sequence",
        "move_id.invoice_line_ids.display_type",
    )
    def _compute_oski_line_number(self):
        numbers_by_move = {}
        for line in self:
            move = line.move_id
            if move not in numbers_by_move:
                numbers_by_move[move] = self._oski_numbers(move)
            line.oski_line_number = numbers_by_move[move].get(line.id, 0)

    @api.model
    def _oski_numbers(self, move):
        """Return {line id: number} for the product lines of an invoice."""
        # Journal entries: every line is a "product" line but none is an
        # invoice line, so nothing is numbered.
        if not move.is_invoice(include_receipts=True):
            return {}
        # Same order as the lines list: sequence, then id. A line not saved
        # yet (NewId) falls back on the id of its origin, or 0; the sort is
        # stable so the order of the record set is kept.
        ordered = move.invoice_line_ids.sorted(
            key=lambda l: (l.sequence, l._origin.id or 0))
        numbers = {}
        for current in ordered:
            if current.display_type == "product":
                numbers[current.id] = len(numbers) + 1
        return numbers
