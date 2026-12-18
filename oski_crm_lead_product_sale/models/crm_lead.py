from odoo import fields, models


class CrmLead(models.Model):
    _inherit = "crm.lead"

    def _oski_quotation_currency(self):
        """Currency the new quotation will get: the one of the customer's pricelist."""
        company = self.company_id or self.env.company
        pricelist = self.partner_id.with_company(company).property_product_pricelist
        return pricelist.currency_id or company.currency_id

    def _prepare_opportunity_quotation_context(self):
        context = super()._prepare_opportunity_quotation_context()
        if self.oski_line_ids:
            company = self.company_id or self.env.company
            currency = self._oski_quotation_currency()
            today = fields.Date.context_today(self)
            context["default_order_line"] = [
                (0, 0, {
                    "sequence": line.sequence,
                    "product_id": line.product_id.id,
                    "name": line.name,
                    "product_uom_qty": line.product_uom_qty,
                    "product_uom_id": line.product_uom_id.id,
                    # lead prices are in the lead company currency
                    "price_unit": line.currency_id._convert(
                        line.price_unit, currency, company, today)
                    if line.currency_id and line.currency_id != currency else line.price_unit,
                    "discount": line.discount,
                })
                for line in self.oski_line_ids
            ]
        return context
