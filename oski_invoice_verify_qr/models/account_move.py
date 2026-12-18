import base64
import secrets

from odoo import api, fields, models
from odoo.tools.image import image_data_uri


class AccountMove(models.Model):
    _inherit = "account.move"

    oski_verify_token = fields.Char(
        string="Verification token", copy=False, readonly=True, index="btree_not_null",
        groups="account.group_account_invoice,account.group_account_readonly")
    oski_verify_url = fields.Char(
        string="Verification link", compute="_compute_oski_verify_url")
    oski_verify_qr_image = fields.Char(
        string="Verification QR image", compute="_compute_oski_verify_qr_image")

    _sql_constraints = [
        ("oski_verify_token_uniq", "UNIQUE(oski_verify_token)",
         "The verification token must be unique."),
    ]

    @api.depends("oski_verify_token")
    def _compute_oski_verify_url(self):
        for move in self:
            token = move.sudo().oski_verify_token
            move.oski_verify_url = (
                "%s/invoice/verify/%s" % (move.get_base_url().rstrip("/"), token)
                if token else False)

    @api.depends("oski_verify_token")
    def _compute_oski_verify_qr_image(self):
        report = self.env["ir.actions.report"]
        for move in self:
            url = move.oski_verify_url
            if not url:
                move.oski_verify_qr_image = False
                continue
            barcode = report.barcode(
                barcode_type="QR", value=url, width=128, height=128, quiet=False)
            move.oski_verify_qr_image = image_data_uri(base64.b64encode(barcode))

    def _post(self, soft=True):
        posted = super()._post(soft=soft)
        for move in posted.sudo().filtered(
                lambda m: m.move_type in ("out_invoice", "out_refund")
                and not m.oski_verify_token):
            move.oski_verify_token = secrets.token_urlsafe(24)
        return posted
