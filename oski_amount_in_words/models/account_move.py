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

    def _oski_amount_words_parts(self):
        """(document words, Arabic words or "") for the PDF, one per line."""
        self.ensure_one()
        if not self.currency_id:
            return "", ""
        return self.currency_id._oski_document_words_parts(
            self.amount_total, self.partner_id, self.company_id)
