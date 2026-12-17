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
                 "move_ids.sale_line_id", "move_ids.product_id")
    def _compute_oski_totals(self):
        for picking in self:
            moves = picking._oski_priced_moves()
            untaxed = sum(moves.mapped("oski_subtotal"))
            tax = sum(moves.mapped("oski_tax_amount"))
            picking.oski_currency_id = (
                moves[:1].sale_line_id.currency_id or picking.company_id.currency_id)
            picking.oski_amount_untaxed = untaxed
            picking.oski_amount_tax = tax
            picking.oski_amount_total = untaxed + tax

    def _oski_priced_moves(self):
        """Moves valued on the slip (sale line of the same product; kit
        components excluded)."""
        self.ensure_one()
        return self.move_ids.filtered(lambda m: m._oski_is_priced())

    def _oski_aggregate_values(self, line_key):
        """Price cells of an aggregated done row (core key of
        stock.move.line._get_aggregated_product_quantities), from ALL the moves
        feeding it. Unit price / discount are None unless identical for every move."""
        self.ensure_one()
        MoveLine = self.env["stock.move.line"]
        by_move = {}
        for ml in self.move_line_ids:
            if MoveLine._get_aggregated_properties(move_line=ml)["line_key"] != line_key:
                continue
            move = ml.move_id
            qty = ml.product_uom_id._compute_quantity(ml.quantity, move.product_uom)
            by_move[move] = by_move.get(move, 0.0) + qty
        moves = self.env["stock.move"].concat(*by_move)
        sold = moves.filtered(lambda m: m._oski_is_priced())
        if not sold:
            return {}
        currency = sold[0].oski_currency_id
        values = {
            "subtotal": sum(m._oski_amounts(by_move[m])[0] for m in sold),
            "currency": currency,
            "price_unit": None,
            "discount": None,
        }
        if len(sold) == len(moves):
            if len({(m.oski_price_unit, m.oski_currency_id.id) for m in sold}) == 1:
                values["price_unit"] = sold[0].oski_price_unit
            if len({m.oski_discount for m in sold}) == 1:
                values["discount"] = sold[0].oski_discount
        return values
