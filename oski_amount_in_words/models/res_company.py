# -*- coding: utf-8 -*-
from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    oski_amount_words_mode = fields.Selection(
        [("document", "Document language"),
         ("document_ar", "Document language + Arabic")],
        string="Amount in Words",
        default="document",
        required=True,
    )
