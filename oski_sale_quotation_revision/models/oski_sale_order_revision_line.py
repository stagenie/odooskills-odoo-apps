# -*- coding: utf-8 -*-
from odoo import fields, models


class OskiSaleOrderRevisionLine(models.Model):
    _name = "oski.sale.order.revision.line"
    _description = "Quotation Revision Line"
    _order = "revision_id, sequence, id"

    revision_id = fields.Many2one(
        "oski.sale.order.revision", string="Revision", required=True,
        ondelete="cascade", index=True)
    company_id = fields.Many2one(
        related="revision_id.company_id", store=True, index=True)
    currency_id = fields.Many2one(related="revision_id.currency_id")
    sequence = fields.Integer(string="Sequence", default=10)
    display_type = fields.Selection(
        [("line_section", "Section"), ("line_subsection", "Subsection"),
         ("line_note", "Note")], default=False)
    collapse_prices = fields.Boolean(string="Collapsed Prices")
    collapse_composition = fields.Boolean(string="Collapsed Composition")
    linked_line_id = fields.Many2one(
        "oski.sale.order.revision.line", string="Saved Parent Line",
        ondelete="cascade", index=True)
    combo_item_id = fields.Many2one("product.combo.item", string="Saved Combo Item")
    product_id = fields.Many2one("product.product", string="Product")
    name = fields.Text(string="Description")
    product_uom_qty = fields.Float(
        string="Ordered Quantity", digits="Product Unit")
    product_uom_id = fields.Many2one("uom.uom", string="Unit of Measure")
    price_unit = fields.Float(string="Unit Price", digits="Product Price")
    technical_price_unit = fields.Float(string="Saved Computed Price")
    discount = fields.Float(string="Discount (%)", digits="Discount")
    tax_ids = fields.Many2many("account.tax", string="Taxes")
    price_subtotal = fields.Monetary(
        string="Subtotal", currency_field="currency_id")
