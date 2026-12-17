# -*- coding: utf-8 -*-
from odoo import fields, models


class AccountMove(models.Model):
    _inherit = "account.move"

    oski_amount_words = fields.Char(
        string="Amount in Words (OdooSkills)", compute="_compute_oski_amount_words")

    def _compute_oski_amount_words(self):
        for move in self:
            move.oski_amount_words = move.currency_id._oski_document_words(
                move.amount_total, move.partner_id, move.company_id
            ) if move.currency_id else ""
