# -*- coding: utf-8 -*-
from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    oski_purchase_period_months = fields.Integer(
        related="company_id.oski_purchase_period_months", readonly=False)
    oski_purchase_abc_a = fields.Float(
        related="company_id.oski_purchase_abc_a", readonly=False)
    oski_purchase_abc_b = fields.Float(
        related="company_id.oski_purchase_abc_b", readonly=False)
