# -*- coding: utf-8 -*-
from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    oski_sale_period_months = fields.Integer(
        related="company_id.oski_sale_period_months", readonly=False)
    oski_sale_abc_a = fields.Float(related="company_id.oski_sale_abc_a", readonly=False)
    oski_sale_abc_b = fields.Float(related="company_id.oski_sale_abc_b", readonly=False)
    oski_sale_dormant_factor = fields.Float(
        related="company_id.oski_sale_dormant_factor", readonly=False)
