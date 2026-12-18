# -*- coding: utf-8 -*-
from odoo import Command, _, api, fields, models


class OskiSaleOrderRevision(models.Model):
    _name = "oski.sale.order.revision"
    _description = "Quotation Revision"
    _order = "order_id, revision_number desc, id desc"

    order_id = fields.Many2one(
        "sale.order", string="Quotation", required=True, ondelete="cascade",
        index=True, readonly=True)
    company_id = fields.Many2one(
        related="order_id.company_id", store=True, index=True)
    order_state = fields.Selection(related="order_id.state", string="Quotation Status")
    revision_number = fields.Integer(string="Version No.", readonly=True)
    date = fields.Datetime(
        string="Saved On", default=fields.Datetime.now, readonly=True)
    user_id = fields.Many2one(
        "res.users", string="Saved By", default=lambda self: self.env.user,
        readonly=True)
    currency_id = fields.Many2one("res.currency", readonly=True)
    amount_untaxed = fields.Monetary(
        string="Untaxed Amount", currency_field="currency_id", readonly=True)
    amount_tax = fields.Monetary(
        string="Tax Amount", currency_field="currency_id", readonly=True)
    amount_total = fields.Monetary(
        string="Grand Total", currency_field="currency_id", readonly=True)
    pricelist_id = fields.Many2one(
        "product.pricelist", string="Saved Pricelist", readonly=True)
    payment_term_id = fields.Many2one(
        "account.payment.term", string="Saved Payment Terms", readonly=True)
    terms_note = fields.Html(string="Saved Terms", readonly=True)
    note = fields.Char(string="Reason", readonly=True)
    line_ids = fields.One2many(
        "oski.sale.order.revision.line", "revision_id", string="Saved Lines",
        readonly=True)

    @api.depends("order_id.name", "revision_number")
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = _(
                "%(order)s - Rev. %(number)s",
                order=rec.order_id.name or "", number=rec.revision_number)

    def action_restore(self):
        self.ensure_one()
        order = self.order_id
        order._oski_check_revisable()
        order._oski_snapshot(note=_(
            "Before restoring Rev. %s", self.revision_number))
        order.oski_revision_number += 1
        vals = {"note": self.terms_note}
        if self.pricelist_id:
            vals["pricelist_id"] = self.pricelist_id.id
        vals["payment_term_id"] = self.payment_term_id.id
        order.write(vals)
        order.order_line.unlink()
        rev_lines = self.line_ids.sorted(lambda l: (l.sequence, l.id))
        new_lines = self.env["sale.order.line"].create([{
            "order_id": order.id,
            "sequence": line.sequence,
            "display_type": line.display_type,
            "collapse_prices": line.collapse_prices,
            "collapse_composition": line.collapse_composition,
            "product_id": line.product_id.id,
            "name": line.name,
            "product_uom_qty": line.product_uom_qty,
            "product_uom_id": line.product_uom_id.id,
            "price_unit": line.price_unit,
            # keeps a price typed by hand "manual" (core compares the two)
            "technical_price_unit": line.technical_price_unit,
            "discount": line.discount,
            "tax_ids": [Command.set(line.tax_ids.ids)],
        } for line in rev_lines])
        new_by_rev = dict(zip(rev_lines.ids, new_lines))
        for line, new in zip(rev_lines, new_lines):
            if line.linked_line_id:
                # one write, name included: linking must not recompute the
                # saved description
                new.write({
                    "linked_line_id": new_by_rev[line.linked_line_id.id].id,
                    "combo_item_id": line.combo_item_id.id,
                    "name": line.name,
                })
        for line, new in zip(rev_lines, new_lines):
            if new.name != line.name:  # linking may recompute descriptions
                new.name = line.name
        return True
