# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import UserError


class ProductTemplate(models.Model):
    _inherit = "product.template"

    oski_code_duplicate = fields.Boolean(
        string="Duplicate Reference",
        compute="_compute_oski_code_duplicate",
        search="_search_oski_code_duplicate",
        help="A variant of this product has an internal reference used by another product visible to you.",
    )

    @api.depends_context("uid", "allowed_company_ids")
    def _compute_oski_code_duplicate(self):
        duplicates = self.env["product.product"]._oski_duplicate_codes()
        for template in self:
            codes = template.with_context(active_test=False).product_variant_ids.mapped("default_code")
            template.oski_code_duplicate = any(code in duplicates for code in codes if code)

    @api.model
    def _search_oski_code_duplicate(self, operator, value):
        if operator not in ("=", "!="):
            # 18 search methods cannot return NotImplemented (19 can)
            raise UserError(_("Operation not supported"))
        codes = list(self.env["product.product"]._oski_duplicate_codes())
        domain = [("product_variant_ids.default_code", "in", codes)]
        if (operator == "=") == bool(value):
            return domain
        return ["!"] + domain

    @api.model_create_multi
    def create(self, vals_list):
        # The variants are created inside super(): number them only once the
        # template is complete, so that a reference typed on the template
        # (written by the core on its single variant after creation) wins.
        # The skip key lives only for this super() call.
        skip = self.env.context.get("oski_skip_code")
        templates = super(ProductTemplate, self.with_context(oski_skip_code=True)).create(vals_list)
        templates = templates.with_env(self.env).with_context(oski_skip_code=False)
        if not skip:
            templates.with_context(active_test=False).product_variant_ids._oski_assign_code()
        return templates

    def action_oski_assign_code(self):
        variants = self.with_context(active_test=False).product_variant_ids
        return variants.with_env(self.env).action_oski_assign_code()
