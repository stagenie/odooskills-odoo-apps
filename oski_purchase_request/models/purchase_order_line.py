# -*- coding: utf-8 -*-
from odoo import fields, models


class PurchaseOrderLine(models.Model):
    _inherit = "purchase.order.line"

    oski_request_line_id = fields.Many2one(
        "oski.purchase.request.line", string="Purchase Request Line", index="btree_not_null",
        copy=False, ondelete="set null")


class PurchaseOrder(models.Model):
    _inherit = "purchase.order"

    oski_request_ids = fields.Many2many(
        "oski.purchase.request", string="Purchase Requests", compute="_compute_oski_requests",
        groups="oski_purchase_request.group_request_approver")
    oski_request_count = fields.Integer(
        string="Purchase Request Count", compute="_compute_oski_requests",
        groups="oski_purchase_request.group_request_approver")

    def _compute_oski_requests(self):
        for order in self:
            requests = order.order_line.oski_request_line_id.request_id
            order.oski_request_ids = requests
            order.oski_request_count = len(requests)

    def action_view_oski_requests(self):
        self.ensure_one()
        action = self.env["ir.actions.act_window"]._for_xml_id(
            "oski_purchase_request.action_oski_purchase_request")
        requests = self.oski_request_ids
        if len(requests) == 1:
            action.update({"views": [(False, "form")], "view_mode": "form", "res_id": requests.id})
        else:
            action["domain"] = [("id", "in", requests.ids)]
        action["context"] = {}
        return action
