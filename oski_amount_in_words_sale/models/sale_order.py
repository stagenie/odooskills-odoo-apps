# -*- coding: utf-8 -*-
from odoo import fields, models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    amount_total_words = fields.Char(
        string="Amount in Words", compute="_compute_amount_total_words")

    def _compute_amount_total_words(self):
        for order in self:
            order.amount_total_words = order.currency_id._oski_document_words(
                order.amount_total, order.partner_id, order.company_id
            ) if order.currency_id else ""
