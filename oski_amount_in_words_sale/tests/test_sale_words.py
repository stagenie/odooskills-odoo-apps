# -*- coding: utf-8 -*-
from odoo import Command
from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestSaleWords(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # --load-language=fr_FR,... makes the admin user French and deactivates en_US: tests read English
        cls.env["res.lang"]._activate_lang("en_US")
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))

    def test_quotation_pdf_line(self):
        partner = self.env["res.partner"].create({"name": "Client EN", "lang": "en_US"})
        product = self.env["product.product"].create({"name": "Widget", "list_price": 100.0})
        order = self.env["sale.order"].create({
            "partner_id": partner.id,
            "order_line": [Command.create({"product_id": product.id, "product_uom_qty": 3})],
        })
        self.assertTrue(order.oski_amount_words)
        html, _fmt = self.env["ir.actions.report"]._render_qweb_html(
            "sale.action_report_saleorder", order.ids)
        self.assertIn("Amount in words", html.decode())
