# -*- coding: utf-8 -*-
from odoo import api, fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    oski_customer_code_count = fields.Integer(
        string="Customer Code Count", compute="_compute_oski_customer_code_count")

    @api.depends_context("allowed_company_ids")
    def _compute_oski_customer_code_count(self):
        commercial = self.commercial_partner_id
        groups = self.env["oski.product.customer.code"]._read_group(
            [("partner_id", "in", commercial.ids)], ["partner_id"], ["__count"])
        counts = {partner.id: count for partner, count in groups}
        for partner in self:
            partner.oski_customer_code_count = counts.get(partner.commercial_partner_id.id, 0)

    def action_view_oski_customer_codes(self):
        self.ensure_one()
        commercial = self.commercial_partner_id
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Customer Codes"),
            "res_model": "oski.product.customer.code",
            "view_mode": "list,form",
            "domain": [("partner_id", "=", commercial.id)],
            "context": {"default_partner_id": commercial.id},
        }
