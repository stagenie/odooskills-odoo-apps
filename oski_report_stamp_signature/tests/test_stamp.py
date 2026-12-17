# -*- coding: utf-8 -*-
import io

from odoo import Command
from odoo.tests.common import TransactionCase, tagged
from odoo.tools import BinaryBytes


def _png():
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (40, 20), (200, 30, 30)).save(buf, "PNG")
    return BinaryBytes(buf.getvalue())


@tagged("post_install", "-at_install")
class TestStamp(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.company.write({
            "oski_stamp_image": _png(),
            "oski_signature_image": _png(),
            "oski_stamp_invoice": True,
            "oski_stamp_posted_only": True,
        })
        cls.partner = cls.env["res.partner"].create({"name": "Client", "lang": "en_US"})

    def _invoice(self, post=True):
        move = self.env["account.move"].create({
            "move_type": "out_invoice",
            "partner_id": self.partner.id,
            "invoice_line_ids": [Command.create({
                "name": "Service", "quantity": 1, "price_unit": 100.0, "tax_ids": [],
            })],
        })
        if post:
            move.action_post()
        return move

    def _html(self, xmlid, records):
        html, _fmt = self.env["ir.actions.report"]._render_qweb_html(xmlid, records.ids)
        return html.decode()

    def test_posted_invoice_has_stamp(self):
        html = self._html("account.account_invoices", self._invoice())
        self.assertIn("oski_stamp_block", html)
        self.assertIn('alt="Company stamp"', html)
        self.assertIn('alt="Signature"', html)

    def test_draft_invoice_no_stamp(self):
        html = self._html("account.account_invoices", self._invoice(post=False))
        self.assertNotIn("oski_stamp_block", html)

    def test_posted_only_off(self):
        self.company.oski_stamp_posted_only = False
        html = self._html("account.account_invoices", self._invoice(post=False))
        self.assertIn("oski_stamp_block", html)

    def test_no_image_no_block(self):
        self.company.write({"oski_stamp_image": False, "oski_signature_image": False})
        html = self._html("account.account_invoices", self._invoice())
        self.assertNotIn("oski_stamp_block", html)
        self.assertNotIn("Company stamp", html)

    def test_invoice_flag_off(self):
        self.company.oski_stamp_invoice = False
        html = self._html("account.account_invoices", self._invoice())
        self.assertNotIn("oski_stamp_block", html)

    def test_image_resized(self):
        from PIL import Image
        buf = io.BytesIO()
        Image.new("RGB", (2000, 1000)).save(buf, "PNG")
        self.company.oski_stamp_image = BinaryBytes(buf.getvalue())
        img = Image.open(io.BytesIO(self.company.oski_stamp_image.content))
        self.assertLessEqual(max(img.size), 512)

    def test_sale_order_stamp(self):
        if "oski_stamp_sale" not in self.env["res.company"]._fields or \
                not self.env["ir.module.module"].search_count(
                    [("name", "=", "oski_report_stamp_signature_sale"), ("state", "=", "installed")]):
            self.skipTest("glue module not installed")
        product = self.env["product.product"].create({"name": "Widget", "list_price": 10.0})
        order = self.env["sale.order"].create({
            "partner_id": self.partner.id,
            "order_line": [Command.create({"product_id": product.id, "product_uom_qty": 1})],
        })
        self.assertNotIn("oski_stamp_block", self._html("sale.action_report_saleorder", order))
        self.company.oski_stamp_sale = True
        self.assertIn("oski_stamp_block", self._html("sale.action_report_saleorder", order))

    def test_purchase_order_stamp(self):
        if not self.env["ir.module.module"].search_count(
                [("name", "=", "oski_report_stamp_signature_purchase"), ("state", "=", "installed")]):
            self.skipTest("glue module not installed")
        product = self.env["product.product"].create({"name": "Part", "standard_price": 5.0})
        vendor = self.env["res.partner"].create({"name": "Vendor"})
        po = self.env["purchase.order"].create({
            "partner_id": vendor.id,
            "order_line": [Command.create({"product_id": product.id, "product_qty": 1, "price_unit": 5.0})],
        })
        self.assertNotIn("oski_stamp_block", self._html("purchase.action_report_purchase_order", po))
        self.company.oski_stamp_purchase = True
        self.assertIn("oski_stamp_block", self._html("purchase.action_report_purchase_order", po))

    def test_delivery_slip_stamp(self):
        if not self.env["ir.module.module"].search_count(
                [("name", "=", "oski_report_stamp_signature_stock"), ("state", "=", "installed")]):
            self.skipTest("glue module not installed")
        picking_type = self.env["stock.picking.type"].search(
            [("code", "=", "outgoing"), ("company_id", "=", self.company.id)], limit=1)
        picking = self.env["stock.picking"].create({
            "picking_type_id": picking_type.id,
            "partner_id": self.partner.id,
            "location_id": picking_type.default_location_src_id.id,
            "location_dest_id": self.env.ref("stock.stock_location_customers").id,
        })
        self.assertNotIn("oski_stamp_block", self._html("stock.action_report_delivery", picking))
        self.company.oski_stamp_picking = True
        self.assertIn("oski_stamp_block", self._html("stock.action_report_delivery", picking))

    def test_with_amount_in_words(self):
        installed = self.env["ir.module.module"].search_count(
            [("name", "=", "oski_amount_in_words"), ("state", "=", "installed")])
        if not installed:
            self.skipTest("oski_amount_in_words not installed")
        self.env["res.lang"]._activate_lang("en_US")
        self.env.company.currency_id.active = True
        self.env.company.display_invoice_amount_total_words = True
        html = self._html("account.account_invoices", self._invoice())
        self.assertIn("Total amount in words", html)
        self.assertIn("oski_stamp_block", html)
        self.assertLess(html.index("Total amount in words"), html.index("oski_stamp_block"))
