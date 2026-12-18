from odoo.addons.account.tests.common import AccountTestInvoicingHttpCommon
from odoo.tests.common import tagged


EN = {"Accept-Language": "en-US,en;q=0.9"}


@tagged("post_install", "-at_install", "oski_invoice_verify_qr")
class TestInvoiceVerifyQr(AccountTestInvoicingHttpCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
        cls.env["res.lang"]._activate_lang("en_US")
        cls.partner_a.lang = "en_US"
        cls.partner_a.name = "Verify Customer SA"
        cls.partner_a.street = "12 Secret Street"

    def _invoice(self, move_type="out_invoice", post=True):
        move = self.init_invoice(move_type, partner=self.partner_a,
                                 invoice_date="2026-01-15", amounts=[100.0], post=post)
        return move

    def _html(self, move):
        return self.env["ir.actions.report"]._render_qweb_html(
            "account.account_invoices", move.ids)[0].decode()

    def test_token_set_on_post_only(self):
        move = self._invoice(post=False)
        self.assertFalse(move.oski_verify_token)
        self.assertFalse(move.oski_verify_url)
        move.action_post()
        token = move.oski_verify_token
        self.assertTrue(token)
        self.assertIn("/invoice/verify/" + token, move.oski_verify_url)
        move.button_draft()
        self.assertEqual(move.oski_verify_token, token)
        move.action_post()
        self.assertEqual(move.oski_verify_token, token)
        bill = self._invoice("in_invoice")
        self.assertFalse(bill.oski_verify_token)
        credit = self._invoice("out_refund")
        self.assertTrue(credit.oski_verify_token)

    def test_token_unique_and_not_portal_token(self):
        a, b = self._invoice(), self._invoice()
        self.assertNotEqual(a.oski_verify_token, b.oski_verify_token)
        self.assertGreaterEqual(len(a.oski_verify_token), 32)
        a._portal_ensure_token()
        self.assertNotEqual(a.oski_verify_token, a.access_token)
        self.assertFalse(a.copy().oski_verify_token)

    def test_verify_page_shows_minimal_data(self):
        move = self._invoice()
        res = self.url_open("/invoice/verify/" + move.oski_verify_token, headers=EN)
        self.assertEqual(res.status_code, 200)
        body = res.text
        self.assertIn(move.name, body)
        self.assertIn(self.env.company.name, body)
        self.assertIn("Verify Customer SA", body)
        self.assertIn("Posted", body)
        self.assertIn("noindex", body)
        self.assertNotIn("12 Secret Street", body)
        self.assertNotIn("/my/invoices", body)
        self.assertNotIn(move.access_token or "no-token", body)

    def test_verify_page_follows_the_reading_direction(self):
        self.env["res.lang"]._activate_lang("ar_001")
        move = self._invoice()
        url = "/invoice/verify/" + move.oski_verify_token
        rtl = self.url_open(url, headers={"Accept-Language": "ar-001"})
        self.assertIn('dir="rtl"', rtl.text)
        ltr = self.url_open(url, headers=EN)
        self.assertIn('dir="ltr"', ltr.text)

    def test_wrong_token_404(self):
        self._invoice()
        self.assertEqual(self.url_open("/invoice/verify/nope").status_code, 404)

    def test_nul_or_long_token_404(self):
        move = self._invoice()
        token = move.oski_verify_token
        self.assertEqual(self.url_open("/invoice/verify/abc%00def").status_code, 404)
        self.assertEqual(self.url_open("/invoice/verify/" + token + "%00").status_code, 404)
        self.assertEqual(self.url_open("/invoice/verify/" + "a" * 65).status_code, 404)

    def test_cancelled_shows_cancelled(self):
        move = self._invoice()
        token = move.oski_verify_token
        move.button_draft()
        move.button_cancel()
        res = self.url_open("/invoice/verify/" + token, headers=EN)
        self.assertEqual(res.status_code, 200)
        self.assertIn("Cancelled", res.text)

    def test_draft_token_not_resolvable(self):
        move = self._invoice(post=False)
        self.assertEqual(self.url_open("/invoice/verify/" + "x" * 32).status_code, 404)
        self.assertFalse(move.oski_verify_token)

    def test_report_has_qr_when_enabled(self):
        move = self._invoice()
        self.assertTrue(self.env.company.oski_invoice_verify_qr)
        html = self._html(move)
        self.assertIn("Scan to verify this invoice", html)
        self.assertIn("oski_verify_qr", html)

    def test_report_no_qr_when_disabled(self):
        move = self._invoice()
        self.env.company.oski_invoice_verify_qr = False
        self.assertNotIn("Scan to verify this invoice", self._html(move))

    def test_report_no_qr_on_draft(self):
        move = self._invoice(post=False)
        self.assertNotIn("Scan to verify this invoice", self._html(move))
