# -*- coding: utf-8 -*-
from odoo import api, fields, models
from odoo.exceptions import ValidationError


class OskiProductCustomerCode(models.Model):
    _name = "oski.product.customer.code"
    _description = "Customer Product Code"
    _order = "partner_id, product_tmpl_id, id"
    _check_company_auto = True

    partner_id = fields.Many2one(
        "res.partner", string="Customer", required=True, index=True, ondelete="cascade")
    product_tmpl_id = fields.Many2one(
        "product.template", string="Product", required=True, index=True, ondelete="cascade",
        check_company=True)
    product_id = fields.Many2one(
        "product.product", string="Product Variant", ondelete="cascade",
        domain="[('product_tmpl_id', '=', product_tmpl_id)]",
        help="Leave empty to apply to every variant of the product.")
    code = fields.Char(string="Customer Product Code", required=True)
    name = fields.Char(string="Customer Product Name", translate=True)
    company_id = fields.Many2one(
        "res.company", string="Company", default=lambda self: self.env.company, index=True)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            self._oski_normalize_partner(vals)
        return super().create(vals_list)

    def write(self, vals):
        self._oski_normalize_partner(vals)
        return super().write(vals)

    @api.model
    def _oski_normalize_partner(self, vals):
        """A code belongs to the commercial entity, never to a contact."""
        if vals.get("partner_id"):
            partner = self.env["res.partner"].browse(vals["partner_id"])
            vals["partner_id"] = partner.commercial_partner_id.id

    @api.constrains("product_id", "product_tmpl_id")
    def _check_variant_belongs_to_template(self):
        for rec in self:
            if rec.product_id and rec.product_id.product_tmpl_id != rec.product_tmpl_id:
                raise ValidationError(self.env._("The variant does not belong to the selected product."))

    @api.onchange("product_tmpl_id")
    def _onchange_product_tmpl_id(self):
        if self.product_id.product_tmpl_id != self.product_tmpl_id:
            self.product_id = False

    @api.model
    def _oski_find(self, partner, product, company):
        """Code row of the commercial entity of `partner` for `product`.

        A row for the exact variant beats a row for the template; inside the
        same level a row of `company` beats a row without company. Rows of
        another company are never returned.
        """
        if not partner or not product:
            return self.browse()
        commercial = partner.commercial_partner_id
        rows = self.search([
            ("partner_id", "=", commercial.id),
            ("product_tmpl_id", "=", product.product_tmpl_id.id),
            ("product_id", "in", [False, product.id]),
            ("company_id", "in", [False, company.id] if company else [False]),
        ])
        if not rows:
            return rows
        best = rows.sorted(lambda r: (
            0 if r.product_id else 1,
            0 if r.company_id else 1,
            r.id,
        ))[0]
        return best
