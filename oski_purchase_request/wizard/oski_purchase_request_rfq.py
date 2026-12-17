# -*- coding: utf-8 -*-
from odoo import fields, models
from odoo.exceptions import UserError


class OskiPurchaseRequestRfq(models.TransientModel):
    _name = "oski.purchase.request.rfq"
    _description = "Purchase Request: choose vendors"

    request_ids = fields.Many2many("oski.purchase.request", string="Purchase Requests")
    line_ids = fields.One2many("oski.purchase.request.rfq.line", "wizard_id", string="Lines without Vendor")

    def action_confirm(self):
        self.ensure_one()
        self.request_ids._oski_check_approver()
        missing = self.line_ids.filtered(lambda l: not l.partner_id)
        if missing:
            raise UserError(self.env._(
                "Choose a vendor for: %s", ", ".join(missing.mapped("name"))))
        for line in self.line_ids:
            line.request_line_id.partner_id = line.partner_id
        return self.request_ids.action_create_rfq()


class OskiPurchaseRequestRfqLine(models.TransientModel):
    _name = "oski.purchase.request.rfq.line"
    _description = "Purchase Request: vendor of a line"

    wizard_id = fields.Many2one("oski.purchase.request.rfq", required=True, ondelete="cascade")
    request_line_id = fields.Many2one("oski.purchase.request.line", string="Request Line", required=True)
    request_id = fields.Many2one(related="request_line_id.request_id", string="Purchase Request")
    product_id = fields.Many2one(related="request_line_id.product_id", string="Product")
    name = fields.Char(related="request_line_id.name", string="Description")
    product_qty = fields.Float(related="request_line_id.qty_remaining", string="Quantity")
    product_uom_id = fields.Many2one(related="request_line_id.product_uom_id", string="Unit")
    company_id = fields.Many2one(related="request_line_id.company_id", string="Company")
    partner_id = fields.Many2one(
        "res.partner", string="Vendor",
        domain="['|', ('company_id', '=', False), ('company_id', '=', company_id)]")


class OskiPurchaseRequestRefuse(models.TransientModel):
    _name = "oski.purchase.request.refuse"
    _description = "Purchase Request: refuse"

    request_ids = fields.Many2many("oski.purchase.request", string="Purchase Requests")
    reason = fields.Text(string="Refusal Reason", required=True)

    def action_confirm(self):
        self.ensure_one()
        return self.request_ids._oski_do_refuse(self.reason)
