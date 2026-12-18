from odoo import models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    def _get_update_prices_lines(self):
        lines = super()._get_update_prices_lines()
        # only the brand-new quotation opened from the opportunity, with the pricelist the
        # form fills in from the customer: an existing order, or a pricelist picked by the
        # user, is repriced as usual
        if (self.env.context.get("oski_keep_lead_prices") and len(self) == 1 and not self._origin
                and self.pricelist_id == self.partner_id.with_company(
                    self.company_id).property_product_pricelist):
            return lines.browse()
        return lines
