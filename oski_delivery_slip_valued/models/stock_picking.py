# -*- coding: utf-8 -*-
from odoo import api, fields, models


class StockPicking(models.Model):
    _inherit = "stock.picking"

    oski_is_valued = fields.Boolean(
        compute="_compute_oski_is_valued", string="Valued Slip")
    oski_currency_id = fields.Many2one(
        "res.currency", compute="_compute_oski_totals", string="Slip Currency")
    oski_amount_untaxed = fields.Monetary(
        compute="_compute_oski_totals", currency_field="oski_currency_id",
        string="Untaxed Amount")
    oski_amount_tax = fields.Monetary(
        compute="_compute_oski_totals", currency_field="oski_currency_id",
        string="Taxes")
    oski_amount_total = fields.Monetary(
        compute="_compute_oski_totals", currency_field="oski_currency_id",
        string="Total")

    @api.depends("partner_id", "picking_type_code", "company_id",
                 "partner_id.commercial_partner_id.oski_delivery_valued",
                 "company_id.oski_delivery_valued_default")
    def _compute_oski_is_valued(self):
        for picking in self:
            partner = picking.partner_id.commercial_partner_id
            choice = partner.oski_delivery_valued or "default"
            if choice == "default":
                valued = picking.company_id.oski_delivery_valued_default
            else:
                valued = choice == "yes"
            picking.oski_is_valued = bool(valued) and picking.picking_type_code == "outgoing"

    @api.depends("move_ids.oski_subtotal", "move_ids.oski_tax_amount",
                 "move_ids.sale_line_id")
    def _compute_oski_totals(self):
        for picking in self:
            moves = picking.move_ids.filtered("sale_line_id")
            untaxed = sum(moves.mapped("oski_subtotal"))
            tax = sum(moves.mapped("oski_tax_amount"))
            picking.oski_currency_id = (
                moves[:1].sale_line_id.currency_id or picking.company_id.currency_id)
            picking.oski_amount_untaxed = untaxed
            picking.oski_amount_tax = tax
            picking.oski_amount_total = untaxed + tax

    def _oski_line_values(self, product, qty):
        """Price cells for a report line grouped by product (done slips)."""
        self.ensure_one()
        move = self.move_ids.filtered(
            lambda m: m.product_id == product and m.sale_line_id)[:1]
        if not move:
            return {}
        subtotal, _tax = move._oski_amounts(qty)
        return {
            "price_unit": move.oski_price_unit,
            "discount": move.oski_discount,
            "subtotal": subtotal,
            "currency": move.oski_currency_id,
        }
