# -*- coding: utf-8 -*-
from odoo import fields, models


class PurchaseOrder(models.Model):
    _inherit = "purchase.order"

    oski_amount_words = fields.Char(
        string="Amount in Words", compute="_compute_oski_amount_words")

    def _compute_oski_amount_words(self):
        for order in self:
            order.oski_amount_words = order.currency_id._oski_document_words(
                order.amount_total, order.partner_id, order.company_id
            ) if order.currency_id else ""

    def _oski_amount_words_parts(self):
        """(document words, Arabic words or "") for the PDF, one per line."""
        self.ensure_one()
        if not self.currency_id:
            return "", ""
        return self.currency_id._oski_document_words_parts(
            self.amount_total, self.partner_id, self.company_id)
