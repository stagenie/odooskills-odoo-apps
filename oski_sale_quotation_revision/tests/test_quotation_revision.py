# -*- coding: utf-8 -*-
from lxml import etree

from odoo import Command
from odoo.exceptions import UserError
from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestQuotationRevision(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["res.lang"]._activate_lang("en_US")
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
        cls.company = cls.env.company
        cls.partner = cls.env["res.partner"].create({"name": "Revision Customer", "lang": "en_US"})
        cls.tax_a = cls.env["account.tax"].create({
            "name": "Rev Tax A", "amount": 10, "amount_type": "percent",
            "type_tax_use": "sale", "company_id": cls.company.id})
        cls.tax_b = cls.env["account.tax"].create({
            "name": "Rev Tax B", "amount": 5, "amount_type": "percent",
            "type_tax_use": "sale", "company_id": cls.company.id})
        cls.product_a = cls.env["product.product"].create(
            {"name": "Rev Product A", "list_price": 100.0})
        cls.product_b = cls.env["product.product"].create(
            {"name": "Rev Product B", "list_price": 50.0})
        cls.order = cls._make_order(cls)
        cls.combo_item_product = cls.env["product.product"].create(
            {"name": "Rev Combo Item", "list_price": 20.0})
        cls.combo = cls.env["product.combo"].create({
            "name": "Rev Combo",
            "combo_item_ids": [Command.create({
                "product_id": cls.combo_item_product.id})],
        })
        cls.combo_product = cls.env["product.product"].create({
            "name": "Rev Combo Product", "type": "combo", "list_price": 30.0,
            "combo_ids": [Command.link(cls.combo.id)],
        })

    def _make_order(self, user=None):
        env = self.env if user is None else self.env(user=user)
        return env["sale.order"].create({
            "partner_id": self.partner.id,
            "order_line": [
                Command.create({"display_type": "line_section",
                                "name": "Section One", "sequence": 1}),
                Command.create({
                    "product_id": self.product_a.id, "product_uom_qty": 3,
                    "price_unit": 100.0, "discount": 10.0, "sequence": 2,
                    "tax_ids": [Command.set((self.tax_a | self.tax_b).ids)]}),
                Command.create({"display_type": "line_note",
                                "name": "A note", "sequence": 3}),
                Command.create({
                    "product_id": self.product_b.id, "product_uom_qty": 2,
                    "price_unit": 50.0, "sequence": 4,
                    "tax_ids": [Command.set(self.tax_a.ids)]}),
            ],
        })

    def _signature(self, order):
        return [
            (l.sequence, l.display_type, l.product_id.id, l.name,
             l.product_uom_qty, l.product_uom_id.id, l.price_unit, l.discount,
             sorted(l.tax_ids.ids))
            for l in order.order_line.sorted(lambda l: (l.sequence, l.id))
        ]

    def test_new_revision_snapshots_lines_and_totals(self):
        order = self.order
        total = order.amount_total
        order.action_oski_new_revision()
        rev = order.oski_revision_ids
        self.assertEqual(len(rev), 1)
        self.assertEqual(rev.revision_number, 0)
        self.assertEqual(rev.amount_total, total)
        self.assertEqual(rev.amount_untaxed, order.amount_untaxed)
        self.assertEqual(rev.amount_tax, order.amount_tax)
        self.assertEqual(rev.currency_id, order.currency_id)
        self.assertEqual(len(rev.line_ids), 4)
        line = rev.line_ids.filtered("product_id")[0]
        self.assertEqual(line.discount, 10.0)
        self.assertEqual(len(line.tax_ids), 2)
        self.assertEqual(order.oski_revision_number, 1)

    def test_revision_number_increments(self):
        order = self.order
        order.action_oski_new_revision()
        order.action_oski_new_revision()
        self.assertEqual(order.oski_revision_number, 2)
        self.assertEqual(
            sorted(order.oski_revision_ids.mapped("revision_number")), [0, 1])

    def test_restore_puts_lines_back(self):
        order = self.order
        section = order.order_line.filtered(
            lambda l: l.display_type == "line_section")
        section.write({"collapse_prices": True, "collapse_composition": True})
        order.note = "<p>Original terms</p>"
        before = self._signature(order)
        total = order.amount_total
        order.action_oski_new_revision()
        order.note = "<p>Changed terms</p>"
        section.write({"collapse_prices": False, "collapse_composition": False})
        order.order_line.filtered("product_id")[0].write(
            {"price_unit": 1.0, "discount": 0.0, "tax_ids": [Command.clear()]})
        order.order_line.filtered(lambda l: l.display_type).unlink()
        self.assertNotEqual(order.amount_total, total)
        order.oski_revision_ids.filtered(
            lambda r: r.revision_number == 0).action_restore()
        self.assertEqual(self._signature(order), before)
        self.assertEqual(order.amount_total, total)
        section = order.order_line.filtered(
            lambda l: l.display_type == "line_section")
        self.assertTrue(section.collapse_prices)
        self.assertTrue(section.collapse_composition)
        self.assertIn("Original terms", order.note)
        self.assertEqual(
            order.order_line.filtered("display_type").mapped("display_type"),
            ["line_section", "line_note"])

    def test_restore_keeps_subsections(self):
        # 20 adds subsections: the saved tree is rebuilt in the same order.
        order = self.env["sale.order"].create({
            "partner_id": self.partner.id,
            "order_line": [
                Command.create({"display_type": "line_section", "name": "Top", "sequence": 1}),
                Command.create({"display_type": "line_subsection", "name": "Sub",
                                "sequence": 2, "collapse_prices": True}),
                Command.create({"product_id": self.product_a.id, "product_uom_qty": 1,
                                "price_unit": 10.0, "sequence": 3}),
            ],
        })
        before = self._signature(order)
        order.action_oski_new_revision()
        order.order_line.unlink()
        order.order_line = [Command.create({
            "product_id": self.product_b.id, "product_uom_qty": 1, "price_unit": 5.0})]
        order.oski_revision_ids.filtered(
            lambda r: r.revision_number == 0).action_restore()
        self.assertEqual(self._signature(order), before)
        sub = order.order_line.filtered(lambda l: l.display_type == "line_subsection")
        self.assertTrue(sub.collapse_prices)
        self.assertEqual(
            order.order_line.filtered("product_id").parent_id, sub)

    def test_restore_snapshots_current_first(self):
        order = self.order
        order.action_oski_new_revision()
        order.order_line.filtered("product_id")[0].price_unit = 1.0
        changed_total = order.amount_total
        rev0 = order.oski_revision_ids
        rev0.action_restore()
        self.assertEqual(len(order.oski_revision_ids), 2)
        pre = order.oski_revision_ids - rev0
        self.assertEqual(pre.amount_total, changed_total)
        self.assertEqual(pre.revision_number, 1)
        self.assertEqual(order.oski_revision_number, 2)
        self.assertIn("Rev. 0", pre.note)

    def test_confirmed_order_refuses(self):
        order = self.order
        order.action_oski_new_revision()
        rev = order.oski_revision_ids
        order.action_confirm()
        with self.assertRaises(UserError):
            order.action_oski_new_revision()
        with self.assertRaises(UserError):
            rev.action_restore()
        order._action_cancel()
        with self.assertRaises(UserError):
            order.action_oski_new_revision()

    def test_copy_resets_revisions(self):
        order = self.order
        order.action_oski_new_revision()
        copy = order.copy()
        self.assertEqual(copy.oski_revision_number, 0)
        self.assertFalse(copy.oski_revision_ids)

    def test_pdf_shows_revision(self):
        order = self.order
        html = self.env["ir.actions.report"]._render_qweb_html(
            "sale.action_report_saleorder", order.ids)[0].decode()
        self.assertNotIn("Rev. ", html)
        order.action_oski_new_revision()
        order.action_oski_new_revision()
        html = self.env["ir.actions.report"]._render_qweb_html(
            "sale.action_report_saleorder", order.ids)[0].decode()
        self.assertIn("Rev. 2", html)

    def test_salesman_can_revise_own_quotation(self):
        salesman = self.env["res.users"].create({
            "name": "Rev Salesman", "login": "rev_salesman",
            "group_ids": [Command.set([
                self.env.ref("base.group_user").id,
                self.env.ref("sales_team.group_sale_salesman").id])],
        })
        order = self._make_order(user=salesman)
        order.user_id = salesman
        order.action_oski_new_revision()
        rev = order.oski_revision_ids
        self.assertEqual(len(rev), 1)
        order.order_line.filtered("product_id")[0].price_unit = 5.0
        rev.action_restore()
        self.assertEqual(len(order.oski_revision_ids), 2)
        self.assertEqual(order.oski_revision_number, 2)
        # another salesman does not see them
        other = self.env["res.users"].create({
            "name": "Other Salesman", "login": "rev_other",
            "group_ids": [Command.set([
                self.env.ref("base.group_user").id,
                self.env.ref("sales_team.group_sale_salesman").id])],
        })
        self.assertFalse(self.env["oski.sale.order.revision"].with_user(other).search(
            [("order_id", "=", order.id)]))

    def test_restore_keeps_combo_links(self):
        order = self.env["sale.order"].create({"partner_id": self.partner.id})
        parent = self.env["sale.order.line"].create({
            "order_id": order.id, "product_id": self.combo_product.id,
            "product_uom_qty": 2})
        item = self.env["sale.order.line"].create({
            "order_id": order.id, "product_id": self.combo_item_product.id,
            "product_uom_qty": 2, "linked_line_id": parent.id,
            "combo_item_id": self.combo.combo_item_ids.id})
        total = order.amount_total
        names = {l.product_id: l.name for l in order.order_line}
        self.assertEqual(len(names), 2)
        order.action_oski_new_revision()
        order.order_line.unlink()
        self.assertFalse(order.order_line)
        order.oski_revision_ids.action_restore()
        parent = order.order_line.filtered(
            lambda l: l.product_id == self.combo_product)
        item = order.order_line.filtered(
            lambda l: l.product_id == self.combo_item_product)
        self.assertEqual(item.linked_line_id, parent)
        self.assertEqual(item.combo_item_id, self.combo.combo_item_ids)
        self.assertEqual(order.amount_total, total)
        for line in order.order_line:
            self.assertEqual(line.name, names[line.product_id])

    def _user(self, login, groups):
        return self.env["res.users"].create({
            "name": login, "login": login,
            "group_ids": [Command.set(
                [self.env.ref("base.group_user").id]
                + [self.env.ref(g).id for g in groups])],
        })

    def _form_fields(self, user):
        """Fields of sale.order that the form sent to this user reads."""
        arch = self.env["sale.order"].with_user(user).get_views(
            [(False, "form")])["views"]["form"]["arch"]
        names = etree.fromstring(arch).xpath(
            "//field[not(ancestor::field)]/@name")
        return arch, {n for n in names if n in self.env["sale.order"]._fields}

    def test_billing_user_opens_revised_order(self):
        # accountants open orders from invoices: the revision tab must not
        # stop the form from loading
        order = self.order
        order.action_oski_new_revision()
        billing = self._user("rev_billing", ["account.group_account_invoice"])
        arch, fields = self._form_fields(billing)
        self.assertFalse("oski_revision_ids" in fields)
        self.assertNotIn("action_oski_new_revision", arch)
        data = order.with_user(billing).web_read(
            {name: {} for name in fields})
        self.assertEqual(data[0]["id"], order.id)
        salesman = self._user(
            "rev_seller_view", ["sales_team.group_sale_salesman"])
        arch, fields = self._form_fields(salesman)
        self.assertTrue("oski_revision_ids" in fields)
        self.assertIn("action_oski_new_revision", arch)

    def test_salesman_revises_and_restores_combo(self):
        salesman = self._user(
            "rev_combo_seller", ["sales_team.group_sale_salesman"])
        env = self.env(user=salesman)
        order = env["sale.order"].create(
            {"partner_id": self.partner.id, "user_id": salesman.id})
        parent = env["sale.order.line"].create({
            "order_id": order.id, "product_id": self.combo_product.id,
            "product_uom_qty": 2})
        env["sale.order.line"].create({
            "order_id": order.id, "product_id": self.combo_item_product.id,
            "product_uom_qty": 2, "linked_line_id": parent.id,
            "combo_item_id": self.combo.combo_item_ids.id})
        total = order.amount_total
        order.action_oski_new_revision()
        rev = order.oski_revision_ids
        saved_item = rev.line_ids.filtered(
            lambda l: l.product_id == self.combo_item_product)
        self.assertEqual(saved_item.linked_line_id.product_id, self.combo_product)
        order.order_line.unlink()
        rev.action_restore()
        parent = order.order_line.filtered(
            lambda l: l.product_id == self.combo_product)
        item = order.order_line.filtered(
            lambda l: l.product_id == self.combo_item_product)
        self.assertEqual(item.linked_line_id, parent)
        self.assertEqual(order.amount_total, total)

    def test_restore_keeps_manual_price(self):
        order = self.env["sale.order"].create({
            "partner_id": self.partner.id,
            "order_line": [Command.create({
                "product_id": self.product_a.id, "product_uom_qty": 1})],
        })
        line = order.order_line
        list_price = line.price_unit
        self.assertNotEqual(list_price, 80.0)
        line.price_unit = 80.0  # negotiated by hand
        line.product_uom_qty = 2
        self.assertEqual(line.price_unit, 80.0)
        order.action_oski_new_revision()
        order.oski_revision_ids.action_restore()
        line = order.order_line
        self.assertEqual(line.price_unit, 80.0)
        line.product_uom_qty = 5
        self.assertEqual(line.price_unit, 80.0)
