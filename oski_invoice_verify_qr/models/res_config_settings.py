from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    oski_invoice_verify_qr = fields.Boolean(
        related="company_id.oski_invoice_verify_qr", readonly=False)
