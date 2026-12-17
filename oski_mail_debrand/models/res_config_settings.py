from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    oski_mail_debrand = fields.Boolean(
        string="Hide Odoo Promotion",
        related="company_id.oski_mail_debrand",
        readonly=False,
    )
