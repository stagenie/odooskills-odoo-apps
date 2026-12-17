# -*- coding: utf-8 -*-
from odoo import api, models


class ProductTemplate(models.Model):
    _inherit = "product.template"

    @api.model_create_multi
    def create(self, vals_list):
        # The variants are created inside super(): number them only once the
        # template is complete, so that a reference typed on the template
        # (written by the core on its single variant after creation) wins.
        skip = self.env.context.get("oski_skip_code")
        templates = super(ProductTemplate, self.with_context(oski_skip_code=True)).create(vals_list)
        templates = templates.with_env(self.env)
        if not skip:
            templates.with_context(active_test=False).product_variant_ids._oski_assign_code()
        return templates

    def action_oski_assign_code(self):
        variants = self.with_context(active_test=False).product_variant_ids
        return variants.with_env(self.env).action_oski_assign_code()
