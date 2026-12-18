# -*- coding: utf-8 -*-
from odoo import _, fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    oski_products_bought_count = fields.Integer(
        string="Distinct Products Bought",
        compute="_compute_oski_products_bought_count",
    )

    def _compute_oski_products_bought_count(self):
        Bought = self.env["oski.partner.product.bought"]
        allowed = self.env.user.has_group("sales_team.group_sale_salesman")
        for partner in self:
            partner.oski_products_bought_count = (
                Bought._count_products(partner) if allowed and partner.id else 0)

    def action_oski_products_bought(self):
        self.ensure_one()
        rows = self.env["oski.partner.product.bought"]._build_rows(self)
        return {
            "type": "ir.actions.act_window",
            "name": _("Products Bought"),
            "res_model": "oski.partner.product.bought",
            "view_mode": "list,pivot",
            "domain": [("id", "in", rows.ids)],
        }
