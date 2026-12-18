from odoo import api, fields, models
from odoo.exceptions import ValidationError


class OskiCrmLeadLine(models.Model):
    _name = "oski.crm.lead.line"
    _description = "Opportunity product line"
    _order = "lead_id, sequence, id"

    lead_id = fields.Many2one("crm.lead", string="Opportunity", required=True, ondelete="cascade", index=True)
    sequence = fields.Integer(string="Order", default=10)
    company_id = fields.Many2one(related="lead_id.company_id", store=True, string="Lead company")
    currency_id = fields.Many2one(
        "res.currency", string="Line currency", compute="_compute_currency_id", store=True)
    product_id = fields.Many2one(
        "product.product", string="Item", required=True, check_company=False,
        domain="[('sale_ok', '=', True)]")
    name = fields.Text(
        string="Line description", compute="_compute_name", store=True, readonly=False)
    product_uom_qty = fields.Float(
        string="Ordered quantity", default=1.0, digits="Product Unit", required=True)
    allowed_uom_ids = fields.Many2many("uom.uom", compute="_compute_allowed_uom_ids")
    product_uom_id = fields.Many2one(
        "uom.uom", string="Measure unit", compute="_compute_product_uom_id",
        store=True, readonly=False, domain="[('id', 'in', allowed_uom_ids)]")
    price_unit = fields.Monetary(
        string="Price per unit", currency_field="currency_id",
        compute="_compute_price_unit", store=True, readonly=False)
    discount = fields.Float(string="Discount (%)", digits="Discount", default=0.0)
    price_subtotal = fields.Monetary(
        string="Line total", currency_field="currency_id", compute="_compute_price_subtotal", store=True)

    @api.depends("lead_id.company_currency")
    def _compute_currency_id(self):
        for line in self:
            line.currency_id = line.lead_id.company_currency or self.env.company.currency_id

    @api.depends("product_id")
    def _compute_name(self):
        for line in self:
            if line.product_id:
                line.name = line.product_id.get_product_multiline_description_sale()
            elif not line.name:
                line.name = False

    @api.depends("product_id", "product_id.uom_id")
    def _compute_allowed_uom_ids(self):
        # Odoo 18: the units of a product are the ones of its unit category.
        for line in self:
            line.allowed_uom_ids = line.product_id.uom_id.category_id.uom_ids

    @api.depends("product_id")
    def _compute_product_uom_id(self):
        for line in self:
            if not line.product_id:
                line.product_uom_id = line.product_uom_id
            elif line.product_uom_id not in line.allowed_uom_ids:
                line.product_uom_id = line.product_id.uom_id

    @api.depends("product_id", "product_uom_id", "currency_id")
    def _compute_price_unit(self):
        for line in self:
            product = line.product_id
            if not product:
                line.price_unit = line.price_unit
                continue
            price = product.list_price + product.price_extra
            if line.product_uom_id:
                price = product.uom_id._compute_price(price, line.product_uom_id)
            product_currency = product.currency_id or line.currency_id
            if line.currency_id and product_currency != line.currency_id:
                price = product_currency._convert(
                    price, line.currency_id,
                    line.lead_id.company_id or self.env.company, fields.Date.context_today(line))
            line.price_unit = price

    @api.depends("product_uom_qty", "price_unit", "discount", "currency_id")
    def _compute_price_subtotal(self):
        for line in self:
            total = line.product_uom_qty * line.price_unit * (1.0 - (line.discount or 0.0) / 100.0)
            line.price_subtotal = line.currency_id.round(total) if line.currency_id else total

    @api.constrains("product_id", "product_uom_id")
    def _check_product_uom_id(self):
        for line in self:
            allowed = line.product_id.uom_id.category_id.uom_ids
            if line.product_id and line.product_uom_id and line.product_uom_id not in allowed:
                raise ValidationError(self.env._(
                    "The unit %(uom)s cannot be used for %(product)s: choose a unit of the same family.",
                    uom=line.product_uom_id.display_name, product=line.product_id.display_name))
