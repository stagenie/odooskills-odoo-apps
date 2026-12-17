# -*- coding: utf-8 -*-
from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    oski_stamp_image = fields.Image(
        related="company_id.oski_stamp_image", readonly=False)
    oski_signature_image = fields.Image(
        related="company_id.oski_signature_image", readonly=False)
    oski_stamp_invoice = fields.Boolean(
        related="company_id.oski_stamp_invoice", readonly=False)
    oski_stamp_sale = fields.Boolean(
        related="company_id.oski_stamp_sale", readonly=False)
    oski_stamp_purchase = fields.Boolean(
        related="company_id.oski_stamp_purchase", readonly=False)
    oski_stamp_picking = fields.Boolean(
        related="company_id.oski_stamp_picking", readonly=False)
    oski_stamp_posted_only = fields.Boolean(
        related="company_id.oski_stamp_posted_only", readonly=False)
