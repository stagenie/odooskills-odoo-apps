# -*- coding: utf-8 -*-
from odoo import fields, models


class AccountMove(models.Model):
    _inherit = "account.move"

    amount_total_words = fields.Char(
        string="Amount in Words", compute="_compute_amount_total_words")

    def _compute_amount_total_words(self):
        for move in self:
            move.amount_total_words = move.currency_id._oski_document_words(
                move.amount_total, move.partner_id, move.company_id
            ) if move.currency_id else ""
