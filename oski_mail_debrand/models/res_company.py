from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    oski_mail_debrand = fields.Boolean(
        string="Hide Odoo Promotion",
        default=True,
        help="Hide the 'Powered by Odoo' mention in outgoing emails and in the "
             "portal. Uncheck to restore the standard display.",
    )
