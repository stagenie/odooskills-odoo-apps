# -*- coding: utf-8 -*-
from odoo import Command
from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestPurchaseWords(TransactionCase):

    def test_purchase_pdf_line(self):
        partner = self.env["res.partner"].create({"name": "Vendor EN", "lang": "en_US"})
        product = self.env["product.product"].create({"name": "Part", "standard_price": 10.0})
        order = self.env["purchase.order"].create({
            "partner_id": partner.id,
            "order_line": [Command.create({
                "product_id": product.id, "product_qty": 5, "price_unit": 10.0})],
        })
        self.assertTrue(order.amount_total_words)
        html, _fmt = self.env["ir.actions.report"]._render_qweb_html(
            "purchase.action_report_purchase_order",
            order.ids)
        self.assertIn("Amount in words", html.decode())
