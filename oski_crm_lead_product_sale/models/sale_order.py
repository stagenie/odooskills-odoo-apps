from odoo import models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    def _get_update_prices_lines(self):
        lines = super()._get_update_prices_lines()
        if self.env.context.get("oski_keep_lead_prices"):
            return lines.browse()
        return lines
