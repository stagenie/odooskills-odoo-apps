# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import UserError

GENERAL_SEQUENCE_CODE = "oski.product.code"


class ProductProduct(models.Model):
    _inherit = "product.product"

    oski_code_duplicate = fields.Boolean(
        string="Duplicate Reference",
        compute="_compute_oski_code_duplicate",
        search="_search_oski_code_duplicate",
        help="Another product visible to you has the same internal reference.",
    )

    @api.model
    def _oski_duplicate_codes(self):
        """References used by more than one product variant, among the
        products the current user may read (record rules apply: references of
        other companies are neither counted nor shown)."""
        groups = self.with_context(active_test=False)._read_group(
            [("default_code", "!=", False)], ["default_code"], having=[("__count", ">", 1)])
        return {code for (code,) in groups}

    @api.depends_context("uid", "allowed_company_ids")
    def _compute_oski_code_duplicate(self):
        duplicates = self._oski_duplicate_codes()
        for product in self:
            product.oski_code_duplicate = bool(product.default_code) and product.default_code in duplicates

    @api.model
    def _search_oski_code_duplicate(self, operator, value):
        if operator not in ("=", "!="):
            # 18 search methods cannot return NotImplemented (19 can)
            raise UserError(_("Operation not supported"))
        codes = list(self._oski_duplicate_codes())
        if (operator == "=") == bool(value):
            return [("default_code", "in", codes)]
        return ["|", ("default_code", "=", False), ("default_code", "not in", codes)]

    @api.model_create_multi
    def create(self, vals_list):
        products = super().create(vals_list)
        if not self.env.context.get("oski_skip_code"):
            products._oski_assign_code()
        return products.with_context(oski_skip_code=False)

    def _oski_next_code(self):
        """Next reference for this product: category chain sequence usable by
        the product company, else the general sequence of the product company
        (or the current company). Read with sudo: creating a product does not
        need sequence rights."""
        self.ensure_one()
        company = self.company_id or self.env.company
        sequence = self.categ_id._oski_code_sequence(company) if self.categ_id else False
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
                "next": {"type": "ir.actions.client", "tag": "soft_reload"},
            },
        }
