from odoo import models


class CrmLead(models.Model):
    _inherit = "crm.lead"

    def _prepare_opportunity_quotation_context(self):
        context = super()._prepare_opportunity_quotation_context()
        if self.oski_line_ids:
            # Odoo 20 re-prices every line when the pricelist is filled in by the form's onchange:
            # the flag keeps the lead prices and discounts for this new quotation.
            context["oski_keep_lead_prices"] = True
            context["default_order_line"] = [
                (0, 0, {
                    "sequence": line.sequence,
                    "product_id": line.product_id.id,
                    "name": line.name,
                    "product_uom_qty": line.product_uom_qty,
                    "product_uom_id": line.product_uom_id.id,
                    "price_unit": line.price_unit,
                    "discount": line.discount,
                })
                for line in self.oski_line_ids
            ]
        return context
