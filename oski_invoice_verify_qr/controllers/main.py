from markupsafe import Markup

from odoo import http, _
from odoo.http import request


class InvoiceVerify(http.Controller):

    @http.route("/invoice/verify/<string:token>", type="http", auth="public",
                website=False, sitemap=False, readonly=True)
    def invoice_verify(self, token, **kwargs):
        # a real token is 32 url-safe characters: anything with NUL or far too long is unknown
        if not token or "\x00" in token or len(token) > 64:
            raise request.not_found()
        move = request.env["account.move"].sudo().search([
            ("oski_verify_token", "=", token),
            ("move_type", "in", ("out_invoice", "out_refund")),
            ("state", "in", ("posted", "cancel")),
        ], limit=1)
        if not move:
            raise request.not_found()
        if move.state == "cancel":
            state = _("Cancelled")
        elif move.payment_state in ("paid", "in_payment"):
            state = _("Paid")
        else:
            state = _("Posted")
        values = {
            "doctype": Markup("<!DOCTYPE html>"),
            "company_name": move.company_id.name,
            "number": move.name,
            "date": move.invoice_date,
            "customer": move.commercial_partner_id.name,
            "amount": move.amount_total,
            "currency": move.currency_id,
            "state": state,
            "lang_dir": request.env["res.lang"]._lang_get(request.env.lang).direction or "ltr",
        }
        response = request.render("oski_invoice_verify_qr.verify_page", values)
        response.headers["X-Robots-Tag"] = "noindex"
        return response
