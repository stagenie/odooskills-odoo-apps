# -*- coding: utf-8 -*-
from datetime import datetime

from odoo.exceptions import AccessError
from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestOskiProductsBought(TransactionCase):
    """Produits achetés par un client (smart button)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
        cls.company = cls.env.company
        cls.company_cur = cls.company.currency_id
        Product = cls.env["product.product"]
        cls.prod_a = Product.create({"name": "Prod A PB", "type": "consu", "list_price": 10.0})
        cls.prod_b = Product.create({"name": "Prod B PB", "type": "consu", "list_price": 20.0})
        cls.company_partner = cls.env["res.partner"].create({"name": "Company PB", "is_company": True})
        cls.contact = cls.env["res.partner"].create({
            "name": "Contact PB", "parent_id": cls.company_partner.id, "type": "contact"})
        cls.other = cls.env["res.partner"].create({"name": "Other PB"})

    def _order(self, partner, lines, date=None, confirm=True, user=None, company=None, extra=None):
        vals = {
            "partner_id": partner.id,
            "order_line": [(0, 0, dict(vals, name="x")) for vals in lines],
        }
        if user:
            vals["user_id"] = user.id
        if company:
            vals["company_id"] = company.id
        vals.update(extra or {})
        order = self.env["sale.order"].with_company(company or self.company).create(vals)
        if confirm:
            order.action_confirm()
        if date:
            order.date_order = date
        return order

    def _rows(self, partner, env=None):
        partner = partner.with_env(env) if env else partner
        action = partner.action_oski_products_bought()
        return partner.env[action["res_model"]].search(action["domain"])

    def test_aggregates_per_product(self):
        self._order(self.company_partner, [
            {"product_id": self.prod_a.id, "product_uom_qty": 2, "price_unit": 10.0},
            {"product_id": self.prod_b.id, "product_uom_qty": 1, "price_unit": 20.0},
        ], date=datetime(2026, 1, 10))
        self._order(self.company_partner, [
            {"product_id": self.prod_a.id, "product_uom_qty": 3, "price_unit": 12.0},
        ], date=datetime(2026, 2, 10))
        rows = self._rows(self.company_partner)
        self.assertEqual(len(rows), 2)
        row_a = rows.filtered(lambda r: r.product_id == self.prod_a)
        self.assertEqual(row_a.qty, 5)
        self.assertAlmostEqual(row_a.amount, 20.0 + 36.0)
        self.assertEqual(row_a.order_count, 2)
        self.assertEqual(row_a.last_date, datetime(2026, 2, 10))
        self.assertEqual(row_a.currency_id, self.company_cur)
        self.assertEqual(rows[0], row_a, "most recent product first")
        self.assertEqual(self.company_partner.oski_products_bought_count, 2)

    def test_last_price_is_most_recent_line(self):
        # the most recent order is created first: id order must not decide (dates, not ids)
        self._order(self.company_partner, [
            {"product_id": self.prod_a.id, "product_uom_qty": 1, "price_unit": 15.0}],
            date=datetime(2026, 3, 1))
        self._order(self.company_partner, [
            {"product_id": self.prod_a.id, "product_uom_qty": 1, "price_unit": 9.0}],
            date=datetime(2026, 1, 1))
        # two lines of one order: the later line wins
        self._order(self.company_partner, [
            {"product_id": self.prod_b.id, "product_uom_qty": 1, "price_unit": 5.0},
            {"product_id": self.prod_b.id, "product_uom_qty": 1, "price_unit": 7.0}],
            date=datetime(2026, 1, 1))
        rows = self._rows(self.company_partner)
        self.assertEqual(rows.filtered(lambda r: r.product_id == self.prod_a).last_price, 15.0)
        self.assertEqual(rows.filtered(lambda r: r.product_id == self.prod_b).last_price, 7.0)

    def test_child_contacts_included(self):
        self._order(self.company_partner, [
            {"product_id": self.prod_a.id, "product_uom_qty": 1, "price_unit": 10.0}])
        self._order(self.contact, [
            {"product_id": self.prod_a.id, "product_uom_qty": 2, "price_unit": 10.0}])
        self._order(self.other, [
            {"product_id": self.prod_a.id, "product_uom_qty": 50, "price_unit": 10.0}])
        for partner in (self.company_partner, self.contact):
            rows = self._rows(partner)
            self.assertEqual(rows.qty, 3, partner.name)
            self.assertEqual(rows.order_count, 2)

    def test_draft_and_cancelled_ignored(self):
        self._order(self.company_partner, [
            {"product_id": self.prod_a.id, "product_uom_qty": 1, "price_unit": 10.0}], confirm=False)
        cancelled = self._order(self.company_partner, [
            {"product_id": self.prod_a.id, "product_uom_qty": 4, "price_unit": 10.0}])
        cancelled._action_cancel()
        self._order(self.company_partner, [
            {"display_type": "line_section", "name": "Section"},
            {"product_id": self.prod_b.id, "product_uom_qty": 2, "price_unit": 20.0}])
        rows = self._rows(self.company_partner)
        self.assertEqual(rows.product_id, self.prod_b)
        self.assertEqual(self.company_partner.oski_products_bought_count, 1)
        self.assertEqual(self._rows(self.other), self.env["oski.partner.product.bought"])

    def test_quantity_in_product_uom(self):
        dozen = self.env.ref("uom.product_uom_dozen")
        self._order(self.company_partner, [
            {"product_id": self.prod_a.id, "product_uom_qty": 1, "product_uom_id": dozen.id, "price_unit": 100.0},
            {"product_id": self.prod_a.id, "product_uom_qty": 2, "price_unit": 10.0}])
        row = self._rows(self.company_partner)
        self.assertEqual(row.qty, 14)
        self.assertEqual(row.product_uom_id, self.prod_a.uom_id)
        self.assertAlmostEqual(row.amount, 120.0)

    def test_combo_parent_ignored_items_counted(self):
        combo = self.env["product.product"].create({
            "name": "Combo PB", "type": "combo", "list_price": 100.0,
            "combo_ids": [(0, 0, {
                "name": "Combo PB choice",
                "combo_item_ids": [(0, 0, {"product_id": self.prod_a.id})],
            })],
        })
        order = self._order(self.company_partner, [
            {"product_id": combo.id, "product_uom_qty": 1}], confirm=False)
        parent = order.order_line
        order.write({"order_line": [(0, 0, {
            "product_id": self.prod_a.id, "product_uom_qty": 1, "price_unit": 8.0,
            "linked_line_id": parent.id, "combo_item_id": combo.combo_ids.combo_item_ids.id,
        })]})
        order.action_confirm()
        rows = self._rows(self.company_partner)
        self.assertEqual(rows.product_id, self.prod_a)

    def test_salesman_own_documents_only(self):
        group = self.env.ref("sales_team.group_sale_salesman")
        Users = self.env["res.users"].with_context(no_reset_password=True)
        mine = Users.create({"name": "Mine PB", "login": "mine_pb", "group_ids": [(6, 0, [
            self.env.ref("base.group_user").id, group.id])]})
        theirs = Users.create({"name": "Theirs PB", "login": "theirs_pb", "group_ids": [(6, 0, [
            self.env.ref("base.group_user").id, group.id])]})
        self._order(self.company_partner, [
            {"product_id": self.prod_a.id, "product_uom_qty": 1, "price_unit": 10.0}], user=mine)
        self._order(self.company_partner, [
            {"product_id": self.prod_b.id, "product_uom_qty": 1, "price_unit": 20.0}], user=theirs)
        env_mine = self.env(user=mine)
        rows = self._rows(self.company_partner, env=env_mine)
        self.assertEqual(rows.product_id, self.prod_a)
        self.assertEqual(self.company_partner.with_env(env_mine).oski_products_bought_count, 1)
        # a manager of all documents sees both
        manager = Users.create({"name": "Mgr PB", "login": "mgr_pb", "group_ids": [(6, 0, [
            self.env.ref("base.group_user").id, self.env.ref("sales_team.group_sale_manager").id])]})
        self.assertEqual(len(self._rows(self.company_partner, env=self.env(user=manager))), 2)

    def test_multi_company_user(self):
        company_b = self.env["res.company"].create({
            "name": "Company B PB", "currency_id": self.env.ref("base.EUR").id})
        usd = self.env.ref("base.USD")
        eur = self.env.ref("base.EUR")
        # rates are read on the order company (B): 1 EUR = 2 USD
        self.env["res.currency.rate"].search([("company_id", "=", company_b.id)]).unlink()
        for cur, rate in ((eur, 1.0), (usd, 2.0)):
            self.env["res.currency.rate"].create({
                "currency_id": cur.id, "name": "2020-01-01", "rate": rate, "company_id": company_b.id})
        self.company.currency_id = usd
        group = self.env.ref("sales_team.group_sale_salesman")
        user = self.env["res.users"].with_context(no_reset_password=True).create({
            "name": "Multi PB", "login": "multi_pb",
            "company_id": self.company.id,
            "company_ids": [(6, 0, [self.company.id, company_b.id])],
            "group_ids": [(6, 0, [self.env.ref("base.group_user").id, group.id])]})
        pricelist_b = self.env["product.pricelist"].create({
            "name": "EUR PB", "currency_id": eur.id, "company_id": company_b.id})
        self._order(self.company_partner, [
            {"product_id": self.prod_a.id, "product_uom_qty": 1, "price_unit": 10.0}], user=user)
        order_b = self._order(self.company_partner, [
            {"product_id": self.prod_a.id, "product_uom_qty": 2, "price_unit": 10.0}],
            company=company_b, user=user, extra={"pricelist_id": pricelist_b.id})
        self.assertEqual(order_b.state, "sale")
        self.assertEqual(order_b.currency_id, eur)
        env_a = self.env(user=user, context=dict(self.env.context, allowed_company_ids=[self.company.id]))
        env_both = self.env(user=user, context=dict(
            self.env.context, allowed_company_ids=[self.company.id, company_b.id]))
        self.assertEqual(self._rows(self.company_partner, env=env_a).qty, 1)
        rows = self._rows(self.company_partner, env=env_both)
        self.assertEqual(rows.qty, 3)
        self.assertEqual(rows.currency_id, usd)
        # 2 x 10 EUR = 20 EUR = 40 USD, plus 10 USD from company A
        self.assertAlmostEqual(rows.amount, 50.0)

    def test_last_price_is_net_of_discount(self):
        self._order(self.company_partner, [
            {"product_id": self.prod_a.id, "product_uom_qty": 4, "price_unit": 10.0, "discount": 50.0}])
        row = self._rows(self.company_partner)
        self.assertAlmostEqual(row.amount, 20.0)
        self.assertAlmostEqual(row.last_price, 5.0)

    def test_rows_private_to_creator(self):
        group = self.env.ref("sales_team.group_sale_salesman")
        Users = self.env["res.users"].with_context(no_reset_password=True)
        base = [self.env.ref("base.group_user").id, group.id]
        user_a = Users.create({"name": "A PB", "login": "a_pb", "group_ids": [(6, 0, base)]})
        user_b = Users.create({"name": "B PB", "login": "b_pb", "group_ids": [(6, 0, base)]})
        order = self._order(self.company_partner, [
            {"product_id": self.prod_a.id, "product_uom_qty": 1, "price_unit": 10.0}], user=user_a)
        rows = self._rows(self.company_partner, env=self.env(user=user_a))
        self.assertEqual(len(rows), 1)
        self.assertEqual(order.user_id, user_a)
        env_b = self.env(user=user_b)
        self.assertFalse(env_b["oski.partner.product.bought"].search([]))
        rows_b = rows.with_env(env_b)
        with self.assertRaises(AccessError):
            rows_b.write({"qty": 99})
        with self.assertRaises(AccessError):
            rows_b.unlink()
        self.assertEqual(rows.with_env(self.env(user=user_a)).qty, 1)

    def test_quantity_has_no_total(self):
        # rows mix products and units: a quantity total means nothing
        Bought = self.env["oski.partner.product.bought"]
        self.assertFalse(Bought.fields_get(["qty"])["qty"].get("aggregator"))
        views = Bought.get_views([(False, "list"), (False, "pivot")])["views"]
        self.assertNotIn('name="qty" sum=', views["list"]["arch"])
        self.assertNotIn('name="qty"', views["pivot"]["arch"])
