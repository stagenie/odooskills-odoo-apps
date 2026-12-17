# -*- coding: utf-8 -*-
import re

from odoo import Command
from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestAmountWords(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # --load-language=fr_FR,... makes the admin user French and deactivates en_US: tests read English
        cls.env["res.lang"]._activate_lang("en_US")
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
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
        self.assertIn(" / ", move.oski_amount_words)
        self.assertTrue(any("ا" <= c <= "ي" for c in move.oski_amount_words))

    def test_arabic_mode_no_duplicate_when_document_is_arabic(self):
        self.company.oski_amount_words_mode = "document_ar"
        partner_ar = self.env["res.partner"].create({"name": "Client AR", "lang": "ar_001"})
        move = self._invoice(partner_ar)
        self.assertNotIn(" / ", move.oski_amount_words)

    def test_document_mode_single_language(self):
        self.company.oski_amount_words_mode = "document"
        move = self._invoice(self.partner_fr)
        self.assertTrue(move.oski_amount_words)
        self.assertNotIn(" / ", move.oski_amount_words)

    def test_currency_without_label_empty(self):
        cur = self.env["res.currency"].create({
            "name": "ZZT", "symbol": "Z", "currency_unit_label": "", "currency_subunit_label": "",
        })
        self.assertEqual(cur._oski_amount_words(10.0, "en_US"), "")
        cur.currency_unit_label = "Zed"
        self.assertEqual(cur._oski_amount_words(10.50, "en_US"), "")
        self.assertIn("zed", cur._oski_amount_words(10.0, "en_US").lower())

    def test_unknown_lang_empty(self):
        self.assertEqual(self.eur._oski_amount_words(10.0, "xx_XX"), "")

    def _html(self, move):
        html, _fmt = self.env["ir.actions.report"]._render_qweb_html(
            "account.account_invoices", move.ids)
        return html.decode()

    def test_core_field_untouched(self):
        field = self.env["account.move"]._fields["amount_total_words"]
        self.assertEqual(field.compute, "_compute_amount_total_words")
        self.assertEqual(self.env["account.move"]._fields["oski_amount_words"].compute,
                         "_compute_oski_amount_words")

    def test_pdf_core_option_document_mode(self):
        self.company.display_invoice_amount_total_words = True
        self.company.oski_amount_words_mode = "document"
        move = self._invoice(self.partner_en)
        html = self._html(move)
        self.assertEqual(html.count("Total amount in words"), 1)
        self.assertIn(move.amount_total_words, html)
        self.assertNotIn(" / ", html.split("Total amount in words")[1].split("</p>")[0])
        self.assertNotIn("oski_amount_in_words", html)

    def test_pdf_core_option_bilingual_mode(self):
        self.company.display_invoice_amount_total_words = True
        self.company.oski_amount_words_mode = "document_ar"
        move = self._invoice(self.partner_en)
        html = self._html(move)
        self.assertEqual(html.count("Total amount in words"), 1)
        self.assertIn(" / ", move.oski_amount_words)
        words, arabic = move._oski_amount_words_parts()
        self.assertTrue(arabic)
        self.assertIn('dir="rtl"', html)
        self.assertRegex(html, r'<span dir="rtl"[^>]*>\s*%s\s*</span>' % re.escape(arabic))
        self.assertNotIn(" / ", html.split("Total amount in words")[1].split("</p>")[0])
        self.assertEqual(html.count(arabic), 1)

    def test_pdf_core_option_off(self):
        self.company.display_invoice_amount_total_words = False
        self.company.oski_amount_words_mode = "document_ar"
        html = self._html(self._invoice(self.partner_en))
        self.assertNotIn("Total amount in words", html)
        self.assertNotIn("Amount in words", html)

    def test_installed_lang_unknown_to_num2words_empty(self):
        # Greek: installed, but num2words has no converter (core falls back to English words).
        self.env["res.lang"]._activate_lang("el_GR")
        self.assertTrue(self.eur.with_context(lang="el_GR").amount_to_text(10.0))
        self.assertEqual(self.eur._oski_amount_words(10.0, "el_GR"), "")
        iso = self.env["res.lang"]._lang_get("el_GR").iso_code
        self.assertFalse(self.env["res.currency"]._oski_num2words_supports(iso))
        partner_el = self.env["res.partner"].create({"name": "Client EL", "lang": "el_GR"})
        self.company.oski_amount_words_mode = "document_ar"
        move = self._invoice(partner_el)
        self.assertEqual(move.oski_amount_words, "")

    def test_settings_arabic_mode_installs_arabic(self):
        arabic = self.env["res.lang"].with_context(active_test=False).search([("code", "=", "ar_001")])
        self.env["res.partner"].with_context(active_test=False).search(
            [("lang", "=", "ar_001")]).lang = "en_US"
        self.env["res.users"].with_context(active_test=False).search(
            [("lang", "=", "ar_001")]).lang = "en_US"
        arabic.active = False
        self.company.oski_amount_words_mode = "document"
        self.assertEqual(self.eur._oski_amount_words(10.0, "ar_001"), "")
        settings = self.env["res.config.settings"].create({"oski_amount_words_mode": "document_ar"})
        settings.execute()
        self.assertEqual(self.company.oski_amount_words_mode, "document_ar")
        self.assertTrue(arabic.active)
        _words, arabic_words = self._invoice(self.partner_en)._oski_amount_words_parts()
        self.assertTrue(any("ا" <= c <= "ي" for c in arabic_words), arabic_words)
