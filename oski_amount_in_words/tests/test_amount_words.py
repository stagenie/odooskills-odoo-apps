# -*- coding: utf-8 -*-
from odoo import Command
from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestAmountWords(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["res.lang"]._activate_lang("fr_FR")
        cls.env["res.lang"]._activate_lang("ar_001")
        cls.eur = cls.env.ref("base.EUR")
        cls.eur.active = True
        cls.company = cls.env.company
        cls.partner_fr = cls.env["res.partner"].create({"name": "Client FR", "lang": "fr_FR"})
        cls.partner_en = cls.env["res.partner"].create({"name": "Client EN", "lang": "en_US"})

    def _invoice(self, partner):
        move = self.env["account.move"].create({
            "move_type": "out_invoice",
            "partner_id": partner.id,
            "currency_id": self.eur.id,
            "invoice_line_ids": [Command.create({
                "name": "Service", "quantity": 1, "price_unit": 1250.50, "tax_ids": [],
            })],
        })
        move.action_post()
        return move

    def test_french_words(self):
        text = self.eur._oski_amount_words(1250.50, "fr_FR").lower()
        self.assertIn("cinquante", text)
        self.assertIn("mille", text)

    def test_arabic_mode(self):
        self.company.oski_amount_words_mode = "document_ar"
        move = self._invoice(self.partner_fr)
        self.assertIn(" / ", move.amount_total_words)
        self.assertTrue(any("ا" <= c <= "ي" for c in move.amount_total_words))

    def test_arabic_mode_no_duplicate_when_document_is_arabic(self):
        self.company.oski_amount_words_mode = "document_ar"
        partner_ar = self.env["res.partner"].create({"name": "Client AR", "lang": "ar_001"})
        move = self._invoice(partner_ar)
        self.assertNotIn(" / ", move.amount_total_words)

    def test_document_mode_single_language(self):
        self.company.oski_amount_words_mode = "document"
        move = self._invoice(self.partner_fr)
        self.assertTrue(move.amount_total_words)
        self.assertNotIn(" / ", move.amount_total_words)

    def test_unknown_lang_empty(self):
        self.assertEqual(self.eur._oski_amount_words(10.0, "xx_XX"), "")

    def test_invoice_pdf_line(self):
        move = self._invoice(self.partner_en)
        html, _fmt = self.env["ir.actions.report"]._render_qweb_html(
            "account.account_invoices", move.ids)
        self.assertIn("Amount in words", html.decode())
