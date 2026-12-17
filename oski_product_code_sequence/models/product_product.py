# -*- coding: utf-8 -*-
from odoo import _, api, models

GENERAL_SEQUENCE_CODE = "oski.product.code"


class ProductProduct(models.Model):
    _inherit = "product.product"

    @api.model_create_multi
    def create(self, vals_list):
        products = super().create(vals_list)
        if not self.env.context.get("oski_skip_code"):
            products._oski_assign_code()
        return products

    def _oski_next_code(self):
        """Next reference for this product: category chain sequence, else the
        general sequence of the product company (or the current company).
        Read with sudo: creating a product does not need sequence rights."""
        self.ensure_one()
        company = self.company_id or self.env.company
        sequence = self.categ_id._oski_code_sequence() if self.categ_id else False
        if sequence:
            return sequence.sudo().with_company(company)._next()
        return self.env["ir.sequence"].sudo().with_company(company).next_by_code(GENERAL_SEQUENCE_CODE)

    def _oski_assign_code(self):
        """Give a reference to the products of self that have none. A code
        already there is never overwritten. Return the products numbered."""
        done = self.browse()
        for product in self.sorted("id"):
            if product.default_code:
                continue
            code = product._oski_next_code()
            if code:
                product.default_code = code
                done |= product
        return done

    def action_oski_assign_code(self):
        done = self._oski_assign_code()
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "type": "success" if done else "info",
                "message": _("%(count)s internal reference(s) assigned.", count=len(done)),
                "next": {"type": "ir.actions.act_window_close"},
            },
        }
