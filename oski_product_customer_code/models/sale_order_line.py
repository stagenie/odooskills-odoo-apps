# -*- coding: utf-8 -*-
from odoo import api, fields, models


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    oski_customer_code = fields.Char(
        string="Customer Product Code", compute="_compute_oski_customer_code",
        store=True, index="btree_not_null", copy=False)

    def _oski_code_row(self):
        self.ensure_one()
        return self.env["oski.product.customer.code"]._oski_find(
            self.order_id.partner_id, self.product_id, self.order_id.company_id)

    @api.depends("product_id", "order_id.partner_id", "order_id.company_id")
    def _compute_oski_customer_code(self):
        for line in self:
            line.oski_customer_code = line._oski_code_row().code or False

    def _oski_apply_code(self, description, row):
        """Put "[code] name" on the first line of the core description."""
        head, sep, rest = description.partition("\n")
        product = self.product_id.with_context(display_default_code=False)
        name = row.name or product.display_name
        return "[%s] %s" % (row.code, name) + sep + rest

    def _get_sale_order_line_multiline_description_sale(self):
        description = super()._get_sale_order_line_multiline_description_sale()
        if self.env.context.get("oski_no_customer_code") or not self.product_id:
            return description
        row = self.env.context.get("oski_customer_code_row") or self._oski_code_row()
        if not row:
            return description
        return self._oski_apply_code(description, row)

    def _oski_auto_names(self):
        """Every description the module may have generated for this line:
        the core one and one per customer code row of the product. A name
        outside this set was typed by hand."""
        self.ensure_one()
        line = self
        lang = line.order_id._get_lang()
        if lang != self.env.lang:
            line = line.with_context(lang=lang)
        line = line.with_context(oski_no_customer_code=True)
        core = line._get_sale_order_line_multiline_description_sale()
        names = {core}
        rows = self.env["oski.product.customer.code"].search([
            ("product_tmpl_id", "=", self.product_id.product_tmpl_id.id),
            ("product_id", "in", [False, self.product_id.id]),
        ])
        for row in rows:
            names.add(line._oski_apply_code(core, row))
        return names

    def _oski_untouched(self):
        """Lines whose description is still an automatic one."""
        return self.filtered(
            lambda l: l.product_id and not l.display_type and (not l.name or l.name in l._oski_auto_names()))

    def _oski_refresh_names(self):
        for line in self:
            lang = line.order_id._get_lang()
            if lang != self.env.lang:
                line = line.with_context(lang=lang)
            line.name = line._get_sale_order_line_multiline_description_sale()

    def _prepare_invoice_line(self, **optional_values):
        res = super()._prepare_invoice_line(**optional_values)
        # The core prepends the plain product name when it is missing from the
        # description; with a customer code the description is kept as is.
        if self.oski_customer_code and self.name and not self.display_type:
            res["name"] = self.name
        return res
