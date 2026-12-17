# -*- coding: utf-8 -*-
from odoo import api, fields, models


class StockMove(models.Model):
    _inherit = "stock.move"

    oski_currency_id = fields.Many2one(
        "res.currency", compute="_compute_oski_values", string="Slip Currency")
    oski_price_unit = fields.Monetary(
        compute="_compute_oski_values", currency_field="oski_currency_id",
        string="Unit Price")
    oski_discount = fields.Float(compute="_compute_oski_values", string="Discount (%)")
    oski_subtotal = fields.Monetary(
        compute="_compute_oski_values", currency_field="oski_currency_id",
        string="Subtotal")
    oski_tax_amount = fields.Monetary(
        compute="_compute_oski_values", currency_field="oski_currency_id",
        string="Taxes")

    def _oski_amounts(self, qty):
        """Return (subtotal, tax) of `qty` (in the move unit) at the sale line price."""
        self.ensure_one()
        line = self.sale_line_id
        if not line:
            return 0.0, 0.0
        if line.product_uom_id and self.product_uom and line.product_uom_id != self.product_uom:
            qty = self.product_uom._compute_quantity(qty, line.product_uom_id)
        unit = line.price_reduce_taxexcl
        currency = line.currency_id
        res = line.tax_ids.compute_all(
            unit, currency, qty, product=line.product_id,
            partner=line.order_id.partner_id)
        subtotal = currency.round(unit * qty)
        return subtotal, currency.round(res["total_included"] - res["total_excluded"])

    @api.depends("quantity", "sale_line_id", "sale_line_id.price_unit",
                 "sale_line_id.discount", "sale_line_id.tax_ids",
                 "sale_line_id.price_subtotal", "sale_line_id.currency_id")
    def _compute_oski_values(self):
        for move in self:
            line = move.sale_line_id
            if line:
                subtotal, tax = move._oski_amounts(move.quantity)
                move.oski_currency_id = line.currency_id
                move.oski_price_unit = line.price_unit
                move.oski_discount = line.discount
                move.oski_subtotal = subtotal
                move.oski_tax_amount = tax
            else:
                move.oski_currency_id = move.company_id.currency_id
                move.oski_price_unit = 0.0
                move.oski_discount = 0.0
                move.oski_subtotal = 0.0
                move.oski_tax_amount = 0.0

    def _oski_row_values(self, qty):
        """Price cells of a report row for `qty` of this move (per-serial rows)."""
        self.ensure_one()
        if not self.sale_line_id:
            return {}
        return {
            "price_unit": self.oski_price_unit,
            "discount": self.oski_discount,
            "subtotal": self._oski_amounts(qty)[0],
            "currency": self.oski_currency_id,
        }
