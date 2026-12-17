# -*- coding: utf-8 -*-
from odoo import fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    oski_document_ids = fields.One2many(
        "oski.partner.document", "partner_id", string="Partner Documents")
    oski_document_count = fields.Integer(
        string="Partner Document Count", compute="_compute_oski_document_count")

    def _oski_document_domain(self):
        self.ensure_one()
        return [("commercial_partner_id", "=", self.commercial_partner_id.id)]

    def _compute_oski_document_count(self):
        Document = self.env["oski.partner.document"]
        commercial = self.commercial_partner_id
        counts = {}
        if commercial.ids and Document.has_access("read"):
            counts = {
                partner.id: count
                for partner, count in Document._read_group(
                    [("commercial_partner_id", "in", commercial.ids)],
                    ["commercial_partner_id"], ["__count"])
            }
        for partner in self:
            partner.oski_document_count = counts.get(partner.commercial_partner_id.id, 0)

    def action_oski_open_documents(self):
        self.ensure_one()
        action = self.env["ir.actions.act_window"]._for_xml_id(
            "oski_partner_document.action_oski_partner_document")
        action["domain"] = self._oski_document_domain()
        action["context"] = {"default_partner_id": self.id}
        return action
