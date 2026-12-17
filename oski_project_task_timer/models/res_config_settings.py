from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    oski_timer_step = fields.Selection(
        related="company_id.oski_timer_step", readonly=False)
    oski_timer_max_hours = fields.Float(
        related="company_id.oski_timer_max_hours", readonly=False)
