# -*- coding: utf-8 -*-
from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    oski_stamp_image = fields.Image(
        string="Company Stamp", max_width=512, max_height=512)
    oski_signature_image = fields.Image(
        string="Company Signature", max_width=512, max_height=512)
    oski_stamp_invoice = fields.Boolean(string="Stamp on Invoices", default=False)
    oski_stamp_sale = fields.Boolean(string="Stamp on Quotations and Orders", default=False)
    oski_stamp_purchase = fields.Boolean(string="Stamp on Purchase Orders", default=False)
    oski_stamp_picking = fields.Boolean(string="Stamp on Delivery Slips", default=False)
    oski_stamp_posted_only = fields.Boolean(
        string="Posted Invoices Only", default=True)
