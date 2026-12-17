# -*- coding: utf-8 -*-
from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    oski_amount_words_mode = fields.Selection(
        related="company_id.oski_amount_words_mode", readonly=False)
