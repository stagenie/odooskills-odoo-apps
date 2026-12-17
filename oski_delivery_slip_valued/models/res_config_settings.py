# -*- coding: utf-8 -*-
from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    oski_delivery_valued_default = fields.Boolean(
        related="company_id.oski_delivery_valued_default", readonly=False)
