# -*- coding: utf-8 -*-
from odoo import Command, _, fields, models
from odoo.exceptions import UserError

OSKI_REVISABLE_STATES = ("draft", "sent")


class SaleOrder(models.Model):
    _inherit = "sale.order"

    oski_revision_number = fields.Integer(
        string="Quotation Version",
        readonly=True,
        copy=False,
        default=0,
        help="Number of times this quotation was revised. 0 = original.",
    )
    oski_revision_ids = fields.One2many(
        "oski.sale.order.revision",
        "order_id",
        string="Saved Versions",
        copy=False,
        readonly=True,
    )

    def _oski_check_revisable(self):
        for order in self:
            if order.state not in OSKI_REVISABLE_STATES:
                raise UserError(_(
                    "Only draft or sent quotations can be revised. %s is not.",
                    order.display_name,
                ))

    def _oski_snapshot(self, note=False):
        """Save the current state of the quotation and return the revision."""
        self.ensure_one()
        self._oski_check_revisable()
        line_vals = []
        for line in self.order_line.sorted(lambda l: (l.sequence, l.id)):
            line_vals.append(Command.create({
                "sequence": line.sequence,
                "display_type": line.display_type,
                "product_id": line.product_id.id,
                "name": line.name,
                "product_uom_qty": line.product_uom_qty,
                "product_uom_id": line.product_uom_id.id,
                "price_unit": line.price_unit,
                "discount": line.discount,
                "tax_ids": [Command.set(line.tax_ids.ids)],
                "price_subtotal": line.price_subtotal,
            }))
        return self.env["oski.sale.order.revision"].create({
            "order_id": self.id,
            "revision_number": self.oski_revision_number,
            "user_id": self.env.user.id,
            "amount_untaxed": self.amount_untaxed,
            "amount_tax": self.amount_tax,
            "amount_total": self.amount_total,
            "currency_id": self.currency_id.id,
            "pricelist_id": self.pricelist_id.id,
            "payment_term_id": self.payment_term_id.id,
            "note": note or self.env.context.get("oski_revision_note") or False,
            "line_ids": line_vals,
        })

    def action_oski_new_revision(self):
        for order in self:
            order._oski_snapshot()
            order.oski_revision_number += 1
        return True
