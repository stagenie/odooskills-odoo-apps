from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    oski_invoice_verify_qr = fields.Boolean(
        string="Verification QR on invoices",
        default=True,
        help="Print a QR code on posted customer invoices and credit notes, "
             "linking to a public page that confirms the document.",
    )
