# -*- coding: utf-8 -*-
from odoo import api, models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    def write(self, vals):
        refresh = self.env["sale.order.line"]
        if "partner_id" in vals:
            for order in self.filtered(lambda o: o.state in ("draft", "sent")):
                refresh |= order.order_line._oski_untouched()
        res = super().write(vals)
        if refresh:
            refresh._oski_refresh_names()
        return res

    @api.onchange("partner_id")
    def _onchange_partner_id_oski_customer_code(self):
        if self.state in ("draft", "sent"):
            self.order_line._oski_untouched()._oski_refresh_names()
