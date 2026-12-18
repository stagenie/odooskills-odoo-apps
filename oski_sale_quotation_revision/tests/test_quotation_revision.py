# -*- coding: utf-8 -*-
from odoo import Command
from odoo.exceptions import UserError
from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestQuotationRevision(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
        cls.company = cls.env.company
        cls.partner = cls.env["res.partner"].create({"name": "Revision Customer"})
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
        before = self._signature(order)
        total = order.amount_total
        order.action_oski_new_revision()
        order.order_line.filtered("product_id")[0].write(
            {"price_unit": 1.0, "discount": 0.0, "tax_ids": [Command.clear()]})
        order.order_line.filtered(lambda l: l.display_type).unlink()
        self.assertNotEqual(order.amount_total, total)
        order.oski_revision_ids.filtered(
            lambda r: r.revision_number == 0).action_restore()
        self.assertEqual(self._signature(order), before)
        self.assertEqual(order.amount_total, total)
        self.assertEqual(
            order.order_line.filtered("display_type").mapped("display_type"),
            ["line_section", "line_note"])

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
