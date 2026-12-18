# -*- coding: utf-8 -*-
from lxml import html as lxml_html

from odoo import Command
from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install", "oski_product_customer_code_stock")
class TestOskiCustomerCodeStock(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["res.lang"]._activate_lang("en_US")
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
        cls.env.user.lang = "en_US"
        cls.customer = cls.env["res.partner"].create(
            {"name": "Oski Customer", "is_company": True, "lang": "en_US"})
        cls.product = cls.env["product.product"].create({
            "name": "Oski Stock Widget", "type": "consu", "is_storable": True,
            "sale_ok": True})
        cls.plain = cls.env["product.product"].create({
            "name": "Oski Plain Item", "type": "consu", "is_storable": True,
            "sale_ok": True})
        cls.warehouse = cls.env["stock.warehouse"].search(
            [("company_id", "=", cls.env.company.id)], limit=1)
        for product in cls.product + cls.plain:
            cls.env["stock.quant"]._update_available_quantity(
                product, cls.warehouse.lot_stock_id, 50)
        cls.env["oski.product.customer.code"].create({
            "partner_id": cls.customer.id,
            "product_tmpl_id": cls.product.product_tmpl_id.id,
            "code": "CUST-STK-1",
            "name": "Customer Stock Widget",
        })

    def _picking(self):
        order = self.env["sale.order"].create({
            "partner_id": self.customer.id,
            "order_line": [Command.create({"product_id": p.id, "product_uom_qty": 2})
                           for p in self.product + self.plain],
        })
        order.action_confirm()
        picking = order.picking_ids
        picking.action_assign()
        self.assertEqual(picking.state, "assigned")
        return picking

    def _doc(self, report, picking):
        return lxml_html.fromstring(
            self.env["ir.actions.report"]._render_qweb_html(report, picking.ids)[0].decode())

    def _cells(self, doc, table, th_name):
        """Texts of the customer reference column, one per body row."""
        tbl = doc.xpath("//table[@name='%s']" % table) if table else \
            doc.xpath("//table[contains(@class, 'o_main_table')]")
        self.assertEqual(len(tbl), 1)
        ths = tbl[0].xpath("./thead/tr/th")
        index = [i for i, th in enumerate(ths) if th.get("name") == th_name]
        self.assertEqual(len(index), 1, "customer reference header missing")
        out = []
        for tr in tbl[0].xpath("./tbody/tr"):
            tds = tr.xpath("./td")
            self.assertEqual(len(tds), len(ths))
            out.append(tds[index[0]].text_content().strip())
        return out

    def test_move_gets_customer_code(self):
        picking = self._picking()
        codes = picking.move_ids.mapped("oski_customer_code")
        self.assertCountEqual(codes, ["CUST-STK-1", False])

    def test_delivery_slip_prints_customer_code(self):
        picking = self._picking()
        doc = self._doc("stock.action_report_delivery", picking)
        self.assertCountEqual(
            self._cells(doc, "stock_move_table", "th_oski_customer_code"), ["CUST-STK-1", ""])
        picking.move_ids.picked = True
        picking._action_done()
        self.assertEqual(picking.state, "done")
        doc = self._doc("stock.action_report_delivery", picking)
        self.assertCountEqual(
            self._cells(doc, "stock_move_line_table", "th_oski_customer_code"), ["CUST-STK-1", ""])

    def test_picking_operations_prints_customer_code(self):
        picking = self._picking()
        doc = self._doc("stock.action_report_picking", picking)
        self.assertCountEqual(
            self._cells(doc, None, "th_oski_customer_code"), ["CUST-STK-1", ""])

    def test_no_column_when_no_code(self):
        order = self.env["sale.order"].create({
            "partner_id": self.customer.id,
            "order_line": [Command.create({"product_id": self.plain.id, "product_uom_qty": 1})],
        })
        order.action_confirm()
        picking = order.picking_ids
        picking.action_assign()
        for report in ("stock.action_report_delivery", "stock.action_report_picking"):
            doc = self._doc(report, picking)
            self.assertFalse(doc.xpath("//th[@name='th_oski_customer_code']"), report)
            self.assertFalse(doc.xpath("//td[@name='td_oski_customer_code']"), report)
        picking.move_ids.picked = True
        picking._action_done()
        doc = self._doc("stock.action_report_delivery", picking)
        self.assertFalse(doc.xpath("//th[@name='th_oski_customer_code']"))
        self.assertFalse(doc.xpath("//td[@name='td_oski_customer_code']"))

    def test_component_move_has_no_code(self):
        # kit components point to the kit's sale line: they must not get its code
        picking = self._picking()
        coded = picking.move_ids.filtered(lambda m: m.product_id == self.product)
        other = picking.move_ids - coded
        other.sale_line_id = coded.sale_line_id
        self.assertEqual(coded.oski_customer_code, "CUST-STK-1")
        self.assertFalse(other.oski_customer_code)
