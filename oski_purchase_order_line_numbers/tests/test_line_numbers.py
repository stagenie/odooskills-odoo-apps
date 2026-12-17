# -*- coding: utf-8 -*-
from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestOskiPurchaseLineNumbers(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["res.lang"]._activate_lang("en_US")
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
        cls.env.user.lang = "en_US"
        cls.partner = cls.env["res.partner"].create({"name": "Vendor Oski", "lang": "en_US"})
        cls.products = cls.env["product.product"].create(
            [{"name": "Product %s" % n} for n in "ABC"])

    def _line(self, product, sequence):
        return (0, 0, {"product_id": product.id, "product_qty": 1.0, "sequence": sequence})

    def _order(self, lines):
        return self.env["purchase.order"].create(
            {"partner_id": self.partner.id, "order_line": lines})

    def _numbers(self, order):
        return order.order_line.sorted(lambda l: (l.sequence, l.id)).mapped("oski_line_number")

    def test_numbers_skip_sections(self):
        order = self._order([
            (0, 0, {"display_type": "line_section", "product_qty": 0, "name": "Sec", "sequence": 5}),
            self._line(self.products[0], 10),
            (0, 0, {"display_type": "line_note", "product_qty": 0, "name": "Note", "sequence": 15}),
            self._line(self.products[1], 20),
            (0, 0, {"display_type": "line_subsection", "product_qty": 0, "name": "Sub", "sequence": 25}),
            self._line(self.products[2], 30),
        ])
        self.assertEqual(self._numbers(order), [0, 1, 0, 2, 0, 3])

    def test_resequence_renumbers(self):
        order = self._order([self._line(p, s) for p, s in
                             zip(self.products, (10, 20, 30))])
        line_a = order.order_line.filtered(lambda l: l.product_id == self.products[0])
        line_c = order.order_line.filtered(lambda l: l.product_id == self.products[2])
        line_a.sequence = 50
        line_c.sequence = 1
        self.assertEqual(line_c.oski_line_number, 1)
        self.assertEqual(line_a.oski_line_number, 3)
        # removing a line renumbers the following ones
        line_b = order.order_line.filtered(lambda l: l.product_id == self.products[1])
        order.write({"order_line": [(2, line_b.id)]})
        self.assertEqual(line_a.oski_line_number, 2)

    def test_pdf_shows_numbers(self):
        from lxml import html as lxml_html
        order = self._order([
            (0, 0, {"display_type": "line_section", "product_qty": 0, "name": "Sec", "sequence": 5}),
            self._line(self.products[0], 10),
            self._line(self.products[1], 20),
            (0, 0, {"display_type": "line_note", "product_qty": 0, "name": "Note", "sequence": 25}),
            self._line(self.products[2], 30),
        ])
        Report = self.env["ir.actions.report"]
        for label, xmlid in (("RFQ", "purchase.report_purchase_quotation"),
                             ("PO", "purchase.action_report_purchase_order")):
            doc = lxml_html.fromstring(
                Report._render_qweb_html(xmlid, order.ids)[0].decode())
            header = doc.xpath("//table[contains(@class,'o_main_table') or .//th[@name='th_oski_line_number']]")[0]
            n_head = len(header.xpath(".//thead//th"))
            self.assertTrue(header.xpath(".//th[@name='th_oski_line_number']"), label)
            numbers = [td.text_content().strip()
                       for td in header.xpath(".//tbody//td[@name='td_oski_line_number']")]
            self.assertEqual(numbers, ["1", "2", "3"], label)
            seen = {"product": 0, "text": 0}
            for tr in header.xpath(".//tbody/tr"):
                if "is-subtotal" in (tr.get("class") or ""):
                    continue
                tds = tr.xpath("./td")
                if tr.xpath("./td[@name='td_oski_line_number']"):
                    self.assertEqual(len(tds), n_head, label)
                    seen["product"] += 1
                else:
                    self.assertIn(len(tds), (2, 3), label)
                    self.assertIn(tds[0].get("name"),
                                  ("td_oski_line_number_section", "td_oski_line_number_note"), label)
                    self.assertEqual(tds[0].text_content().strip(), "", label)
                    self.assertTrue(tds[1].get("colspan"), label)
                    if len(tds) == 3:
                        # Odoo 20 PO: a section spans 5 columns, its subtotal sits under Amount
                        self.assertEqual(1 + int(tds[1].get("colspan")) + 1, n_head, label)
                    seen["text"] += 1
            self.assertEqual(seen, {"product": 3, "text": 2}, label)

    def test_rfq_from_request_numbered(self):
        if "oski.purchase.request" not in self.env:
            self.skipTest("oski_purchase_request not installed")
        vendor = self.env["res.partner"].create({"name": "Vendor Req"})
        products = self.env["product.product"].create([
            {"name": "ReqP %s" % n, "type": "consu", "purchase_ok": True,
             "seller_ids": [(0, 0, {"partner_id": vendor.id, "price": 3.0})]}
            for n in "AB"])
        request = self.env["oski.purchase.request"].create({
            "line_ids": [(0, 0, {"product_id": p.id, "product_qty": 1.0}) for p in products]})
        request.action_submit()
        request.action_approve()
        request.action_create_rfq()
        orders = self.env["purchase.order"].search([("partner_id", "=", vendor.id)])
        self.assertTrue(orders)
        self.assertEqual(self._numbers(orders[0]), [1, 2])
