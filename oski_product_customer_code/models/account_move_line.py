# -*- coding: utf-8 -*-
from odoo import api, models


class AccountMoveLine(models.Model):
    _inherit = "account.move.line"

    @api.depends_context("display_default_code")
    @api.depends("product_id", "name", "sale_line_ids.oski_customer_code")
    def _compute_label(self):
        super()._compute_label()
        for line in self:
            code = line.sale_line_ids[:1].oski_customer_code
            if line.product_id and code and line.name and line.name.startswith("[%s] " % code):
                line.label = line.name
