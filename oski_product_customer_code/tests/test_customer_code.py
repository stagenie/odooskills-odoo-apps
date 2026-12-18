# -*- coding: utf-8 -*-
from odoo import Command
from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install", "oski_product_customer_code")
class TestOskiCustomerCode(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["res.lang"]._activate_lang("en_US")
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
        cls.env.user.lang = "en_US"
        cls.Code = cls.env["oski.product.customer.code"]
        cls.company = cls.env.company
        cls.customer = cls.env["res.partner"].create(
            {"name": "Oski Customer", "is_company": True, "lang": "en_US"})
        cls.child = cls.env["res.partner"].create({
            "name": "Oski Delivery Contact", "parent_id": cls.customer.id,
            "type": "delivery", "lang": "en_US"})
        cls.other_customer = cls.env["res.partner"].create(
            {"name": "Oski Other Customer", "is_company": True, "lang": "en_US"})
        cls.template = cls.env["product.template"].create({
            "name": "Oski Widget", "sale_ok": True, "list_price": 10.0})
        cls.product = cls.template.product_variant_id
        cls.attribute = cls.env["product.attribute"].create({
            "name": "Oski Color", "create_variant": "always",
            "value_ids": [Command.create({"name": "Red"}), Command.create({"name": "Blue"})]})
        cls.multi_template = cls.env["product.template"].create({
            "name": "Oski Gadget", "sale_ok": True,
            "attribute_line_ids": [Command.create({
                "attribute_id": cls.attribute.id,
                "value_ids": [Command.set(cls.attribute.value_ids.ids)]})]})
        cls.red, cls.blue = cls.multi_template.product_variant_ids.sorted("id")
        cls.company2 = cls.env["res.company"].create({"name": "Oski Company 2"})

    def _code(self, partner, template, code, name=False, product=False, company=None):
        return self.Code.create({
            "partner_id": partner.id,
            "product_tmpl_id": template.id,
            "product_id": product.id if product else False,
            "code": code,
            "name": name,
            "company_id": (company or self.company).id,
        })

    def _order(self, partner=None, products=None):
        order = self.env["sale.order"].create({
            "partner_id": (partner or self.customer).id,
            "order_line": [Command.create({"product_id": p.id, "product_uom_qty": 1})
                           for p in (products or self.product)],
        })
        return order

    def test_description_uses_customer_code(self):
        self._code(self.customer, self.template, "CUST-001", "Customer Widget")
        line = self._order().order_line
        self.assertEqual(line.name.split("\n")[0], "[CUST-001] Customer Widget")
        self.assertEqual(line.oski_customer_code, "CUST-001")
        # code without a customer name: the product name is kept
        code = self.Code.search([("code", "=", "CUST-001")])
        code.name = False
        line2 = self._order().order_line
        self.assertEqual(line2.name.split("\n")[0], "[CUST-001] Oski Widget")

    def test_variant_code_beats_template(self):
        self._code(self.customer, self.multi_template, "TPL-1", "Template Name")
        self._code(self.customer, self.multi_template, "RED-1", "Red Name", product=self.red)
        order = self._order(products=self.red + self.blue)
        red_line, blue_line = order.order_line
        self.assertEqual(red_line.oski_customer_code, "RED-1")
        self.assertTrue(red_line.name.startswith("[RED-1] Red Name"))
        self.assertEqual(blue_line.oski_customer_code, "TPL-1")
        self.assertTrue(blue_line.name.startswith("[TPL-1] Template Name"))

    def test_child_contact_uses_commercial_partner(self):
        self._code(self.customer, self.template, "CUST-002", "Parent Name")
        for partner in (self.child, self.customer):
            order = self._order(partner=partner)
            self.assertTrue(order.order_line.name.startswith("[CUST-002] Parent Name"), partner.name)
        # the code of another customer is not used
        order = self._order(partner=self.other_customer)
        self.assertFalse(order.order_line.oski_customer_code)
        self.assertEqual(self.Code._oski_find(self.child, self.product, self.company).code, "CUST-002")

    def test_other_company_code_ignored(self):
        self._code(self.customer, self.template, "OTHER-CO", "Other Company Name", company=self.company2)
        line = self._order().order_line
        self.assertFalse(line.oski_customer_code)
        self.assertEqual(line.label.split("\n")[0], "Oski Widget")
        self.assertFalse(self.Code._oski_find(self.customer, self.product, self.company))
        self.assertEqual(
            self.Code._oski_find(self.customer, self.product, self.company2).code, "OTHER-CO")

    def test_no_code_keeps_core_description(self):
        self.template.description_sale = "Sale text"
        line = self._order().order_line
        # 20: the description holds the sale text only, the label adds the name
        self.assertEqual(line.name, "Sale text")
        self.assertEqual(line.label, "Oski Widget\nSale text")
        self.assertFalse(line.oski_customer_code)

    def test_code_keeps_sale_description_below(self):
        self.template.description_sale = "Sale text"
        self._code(self.customer, self.template, "CUST-003", "Customer Widget")
        line = self._order().order_line
        self.assertEqual(line.name, "[CUST-003] Customer Widget\nSale text")
        self.assertEqual(line.label, "[CUST-003] Customer Widget\nSale text")

    def test_invoice_line_keeps_description(self):
        self._code(self.customer, self.template, "CUST-004", "Customer Widget")
        order = self._order()
        order.action_confirm()
        invoice = order._create_invoices()
        line = invoice.invoice_line_ids.filtered("product_id")
        self.assertTrue(line.name.startswith("[CUST-004] Customer Widget"))
        self.assertTrue(line.label.startswith("[CUST-004] Customer Widget"))

    def test_partner_smart_button_count(self):
        self.assertEqual(self.customer.oski_customer_code_count, 0)
        self._code(self.customer, self.template, "C-1")
        self._code(self.customer, self.multi_template, "C-2")
        self._code(self.other_customer, self.template, "C-3")
        self.customer.invalidate_recordset()
        self.assertEqual(self.customer.oski_customer_code_count, 2)
        self.assertEqual(self.other_customer.oski_customer_code_count, 1)
        action = self.customer.action_view_oski_customer_codes()
        self.assertCountEqual(self.Code.search(action["domain"]).mapped("code"), ["C-1", "C-2"])
        self.assertEqual(action["context"]["default_partner_id"], self.customer.id)

    def test_customer_change_refreshes_untouched_lines_only(self):
        self._code(self.customer, self.template, "CUST-005", "Customer Widget")
        self._code(self.other_customer, self.template, "OTH-005", "Other Widget")
        order = self._order(products=self.product + self.product)
        untouched, edited = order.order_line
        edited.name = "Hand written description"
        order.partner_id = self.other_customer
        self.assertTrue(untouched.name.startswith("[OTH-005] Other Widget"))
        self.assertEqual(untouched.oski_customer_code, "OTH-005")
        self.assertEqual(edited.name, "Hand written description")
        order.partner_id = self.env["res.partner"].create({"name": "Oski Nobody", "lang": "en_US"})
        self.assertFalse(untouched.name)
        self.assertEqual(untouched.label, "Oski Widget")
        self.assertEqual(edited.name, "Hand written description")

    def test_customer_change_onchange_refreshes_untouched_lines_only(self):
        self._code(self.customer, self.template, "CUST-006", "Customer Widget")
        order = self._order(partner=self.other_customer, products=self.product + self.product)
        untouched, edited = order.order_line
        edited.name = "Hand written description"
        order.partner_id = self.customer
        order._onchange_partner_id_oski_customer_code()
        self.assertTrue(untouched.name.startswith("[CUST-006] Customer Widget"))
        self.assertEqual(edited.name, "Hand written description")

    def test_hand_edit_saved_with_customer_change_is_kept(self):
        self._code(self.other_customer, self.template, "OTH-007", "Other Widget")
        order = self._order(products=self.product + self.product)
        first, second = order.order_line
        order.write({
            "partner_id": self.other_customer.id,
            "order_line": [Command.update(first.id, {"name": "Typed in the same save"})],
        })
        self.assertEqual(first.name, "Typed in the same save")
        self.assertTrue(second.name.startswith("[OTH-007] Other Widget"))

    def test_code_on_child_contact_is_stored_on_commercial_partner(self):
        code = self._code(self.child, self.template, "CHILD-1", "Child Name")
        self.assertEqual(code.partner_id, self.customer)
        code.write({"partner_id": self.child.id})
        self.assertEqual(code.partner_id, self.customer)
        line = self._order(partner=self.child).order_line
        self.assertEqual(line.oski_customer_code, "CHILD-1")
        self.child.invalidate_recordset()
        self.assertEqual(self.child.oski_customer_code_count, 1)
        self.assertEqual(self.customer.oski_customer_code_count, 1)
        action = self.child.action_view_oski_customer_codes()
        self.assertEqual(self.Code.search(action["domain"]), code)
        self.assertEqual(action["context"]["default_partner_id"], self.customer.id)

    def test_customer_change_with_deleted_line(self):
        self._code(self.other_customer, self.template, "OTH-008", "Other Widget")
        order = self._order(products=self.product + self.product)
        first, second = order.order_line
        order.write({
            "partner_id": self.other_customer.id,
            "order_line": [Command.delete(first.id)],
        })
        self.assertFalse(first.exists())
        self.assertTrue(second.name.startswith("[OTH-008] Other Widget"))
