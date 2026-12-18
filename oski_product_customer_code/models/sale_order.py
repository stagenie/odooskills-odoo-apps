# -*- coding: utf-8 -*-
from odoo import api, models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    def write(self, vals):
        refresh = {}
        if "partner_id" in vals:
            for order in self.filtered(lambda o: o.state in ("draft", "sent")):
                for line in order.order_line._oski_untouched():
                    refresh[line] = line.name
        res = super().write(vals)
        # a name typed in the same save (order_line commands) is kept
        lines = self.env["sale.order.line"].union(
            *[l for l, old in refresh.items() if l.exists() and l.name == old])
        if lines:
            lines._oski_refresh_names()
        return res

    @api.onchange("partner_id")
    def _onchange_partner_id_oski_customer_code(self):
        if self.state in ("draft", "sent"):
            self.order_line._oski_untouched()._oski_refresh_names()
