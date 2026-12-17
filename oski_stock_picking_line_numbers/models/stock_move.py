# -*- coding: utf-8 -*-
from odoo import api, fields, models


class StockMove(models.Model):
    _inherit = "stock.move"

    oski_line_number = fields.Integer(
        string="No.",
        compute="_compute_oski_line_number",
        help="Number 1..n of the line in its transfer, in display order. "
        "0 for a move outside any transfer.",
    )

    @api.depends(
        "picking_id",
        "picking_id.move_ids",
        "picking_id.move_ids.sequence",
        "picking_id.move_ids_without_package",
        "picking_id.move_ids_without_package.sequence",
    )
    def _compute_oski_line_number(self):
        """Number the moves of each transfer 1..n in display order.

        Display order = ``sequence, id`` (``stock.move._order``). Moves not yet
        saved (onchange) have no id: they keep their position after the saved
        moves of the same sequence (stable sort). Every move of the transfer is
        counted, whatever its state, so a number never changes when a move is
        done or cancelled.

        18: the Operations tab edits ``move_ids_without_package``; in a form
        not saved yet its lines may be missing from ``move_ids``, so both are
        read (a saved transfer has all its moves in ``move_ids``).
        """
        numbers = {}
        for picking in self.picking_id:
            moves = list(picking.move_ids | picking.move_ids_without_package)
            ordered = sorted(
                range(len(moves)),
                key=lambda i: (moves[i].sequence, 0 if moves[i]._origin.id else 1,
                               moves[i]._origin.id or i),
            )
            for number, index in enumerate(ordered, start=1):
                numbers[moves[index]] = number
        for move in self:
            move.oski_line_number = numbers.get(move, 0) if move.picking_id else 0
