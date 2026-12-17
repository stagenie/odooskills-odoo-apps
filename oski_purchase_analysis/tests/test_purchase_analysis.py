# -*- coding: utf-8 -*-
from datetime import timedelta

from odoo import Command, fields
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, new_test_user, tagged

MODELS = ("oski.purchase.abc", "oski.purchase.price.variance", "oski.purchase.lateness",
          "oski.purchase.backlog", "oski.purchase.dependency")


@tagged("post_install", "-at_install")
class TestPurchaseAnalysis(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # a base loaded in French makes the admin French: force English labels
        cls.env["res.lang"]._activate_lang("en_US")
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US", tracking_disable=True))

        Company = cls.env["res.company"]
        cls.company_main = Company.create({"name": "OSPA Main"})
        cls.company_abc = Company.create({"name": "OSPA ABC"})
        cls.company_dep = Company.create({"name": "OSPA Dependency"})
        cls.company_b = Company.create({"name": "OSPA B"})
        cls.env.user.company_ids |= cls.company_main | cls.company_abc | cls.company_dep | cls.company_b

        Partner = cls.env["res.partner"]
        cls.vendor = Partner.create({"name": "OSPA Vendor"})
        cls.v1 = Partner.create({"name": "OSPA Vendor 1"})
        cls.v2 = Partner.create({"name": "OSPA Vendor 2"})
        cls.v3 = Partner.create({"name": "OSPA Vendor 3"})

        cls.unit = cls.env.ref("uom.product_uom_unit")
        # Odoo 18: units belong to a category, factor = units of this UoM per
        # reference unit (a box of 12 has factor 1/12)
        cls.box12 = cls.env["uom.uom"].create({
            "name": "OSPA Box of 12", "category_id": cls.unit.category_id.id,
            "uom_type": "bigger", "factor": 1.0 / 12,
        })
        cls.category = cls.env["product.category"].create({"name": "OSPA Category"})

        Product = cls.env["product.product"]

        def product(name, ptype="consu", **extra):
            vals = {"name": name, "type": ptype, "list_price": 1.0, "standard_price": 1.0,
                    "supplier_taxes_id": [Command.clear()], "taxes_id": [Command.clear()],
                    "uom_id": cls.unit.id, "categ_id": cls.category.id}
            vals.update(extra)
            return Product.create(vals)

        cls.p_gen = product("OSPA Generic")
        cls.p_box = product("OSPA Boxed")
        cls.p_late = product("OSPA Late", is_storable=True)
        cls.p_service = product("OSPA Service", "service")
        cls.p_cancel = product("OSPA Cancelled Only")
        cls.p_dep = product("OSPA Dependency Product")

        cls.purchase_user = new_test_user(
            cls.env, login="ospa_user", groups="purchase.group_purchase_user",
            company_id=cls.company_main.id, company_ids=[Command.set(cls.company_main.ids)])
        cls.manager_b = new_test_user(
            cls.env, login="ospa_manager_b", groups="purchase.group_purchase_manager",
            company_id=cls.company_b.id, company_ids=[Command.set(cls.company_b.ids)])

        # ABC: three vendors 800 / 150 / 50 in a dedicated company
        cls._order(cls.company_abc, cls.v1, [(cls.p_gen, 1, 800.0)], 10)
        cls._order(cls.company_abc, cls.v2, [(cls.p_gen, 1, 150.0)], 10)
        cls._order(cls.company_abc, cls.v3, [(cls.p_gen, 1, 50.0)], 10)

        # Dependency: one category, vendor 1 750, vendor 2 250
        cls._order(cls.company_dep, cls.v1, [(cls.p_dep, 1, 750.0)], 10)
        cls._order(cls.company_dep, cls.v2, [(cls.p_dep, 1, 250.0)], 10)

        # Company B: one order seen only by its own purchase manager
        cls.order_b = cls._order(cls.company_b, cls.vendor, [(cls.p_gen, 1, 70.0)], 5)

        cls.env.flush_all()

    @classmethod
    def _order(cls, company, partner, lines, days_ago, confirm=True):
        """Lines are (product, quantity, unit price[, unit of measure])."""
        line_vals = []
        for spec in lines:
            prod, qty, price = spec[:3]
            vals = {"product_id": prod.id, "product_qty": qty, "price_unit": price,
                    "taxes_id": [Command.clear()]}
            if len(spec) > 3:
                vals["product_uom"] = spec[3].id
            line_vals.append(Command.create(vals))
        order = cls.env["purchase.order"].with_company(company).create({
            "partner_id": partner.id, "company_id": company.id, "order_line": line_vals,
        })
        if confirm:
            order.button_confirm()
        if days_ago is not None:
            when = fields.Datetime.now() - timedelta(days=days_ago)
            cls.env.flush_all()
            cls.env.cr.execute(
                "UPDATE purchase_order SET date_order = %s, date_approve = %s WHERE id = %s",
                (when, when if confirm else None, order.id))
            order.invalidate_recordset(["date_order", "date_approve"])
        return order

    def _rows(self, model, domain, user=None):
        # views are computed by SQL: flush pending writes, drop cached view rows
        self.env.flush_all()
        self.env.invalidate_all()
        records = self.env[model].with_user(user) if user else self.env[model]
        return records.search(domain)

    def _receive(self, order, qty, backorder=True):
        """Validate the open receipt of the order for qty (backorder for the rest,
        unless backorder=False: "No Backorder")."""
        picking = order.picking_ids.filtered(lambda p: p.state not in ("done", "cancel"))
        self.assertEqual(len(picking), 1)
        move = picking.move_ids
        move.quantity = qty
        move.picked = True
        picking.with_context(cancel_backorder=not backorder)._action_done()
        return move

    def _set_late(self, order, move, days):
        line = order.order_line
        planned = fields.Datetime.now() - timedelta(days=10)
        line.date_planned = planned
        self.env.flush_all()
        self.env.cr.execute("UPDATE stock_move SET date = %s WHERE id = %s",
                            (planned + timedelta(days=days), move.id))
        return line

    def _bill(self, order, move_type, qty, post=True):
        line = order.order_line
        bill = self.env["account.move"].with_company(order.company_id).create({
            "move_type": move_type,
            "partner_id": order.partner_id.id,
            "invoice_date": fields.Date.today(),
            "invoice_line_ids": [Command.create({
                "product_id": line.product_id.id, "quantity": qty,
                "price_unit": line.price_unit, "purchase_line_id": line.id,
                "tax_ids": [Command.clear()],
            })],
        })
        if post:
            bill.action_post()
        return bill

    # ------------------------------------------------------------------ ABC
    def test_abc_classes(self):
        rows = self._rows("oski.purchase.abc", [
            ("company_id", "=", self.company_abc.id), ("dimension", "=", "vendor")])
        by_vendor = {r.partner_id: r for r in rows}
        self.assertEqual(len(rows), 3)
        self.assertAlmostEqual(by_vendor[self.v1].amount, 800.0)
        self.assertAlmostEqual(by_vendor[self.v1].share, 80.0)
        self.assertAlmostEqual(by_vendor[self.v2].cumulative_share, 95.0)
        self.assertEqual(by_vendor[self.v1].abc_class, "A")
        self.assertEqual(by_vendor[self.v2].abc_class, "B")
        self.assertEqual(by_vendor[self.v3].abc_class, "C")
        product = self._rows("oski.purchase.abc", [
            ("company_id", "=", self.company_abc.id), ("dimension", "=", "product")])
        self.assertEqual(product.product_id, self.p_gen)
        # a single product with 100 % of the purchases is class A, not C
        self.assertEqual(product.abc_class, "A")
        self.assertAlmostEqual(product.amount, 1000.0)

    # -------------------------------------------------------- price variance
    def test_price_variance_uom(self):
        first = self._order(self.company_main, self.vendor, [(self.p_box, 1, 120.0, self.box12)], 20)
        second = self._order(self.company_main, self.vendor, [(self.p_box, 1, 11.0)], 10)
        rows = self._rows("oski.purchase.price.variance", [("product_id", "=", self.p_box.id)])
        self.assertEqual(len(rows), 2)
        old = rows.filtered(lambda r: r.purchase_line_id == first.order_line)
        new = rows.filtered(lambda r: r.purchase_line_id == second.order_line)
        self.assertAlmostEqual(old.unit_price, 10.0)
        self.assertFalse(old.previous_price)
        self.assertFalse(old.variance_pct)
        self.assertAlmostEqual(new.unit_price, 11.0)
        self.assertAlmostEqual(new.previous_price, 10.0)
        self.assertAlmostEqual(new.variance_pct, 10.0)
        # weighted average over the period: (120 + 11) / 13 units
        self.assertAlmostEqual(new.period_avg_price, 131.0 / 13, places=4)
        Variance = self.env["oski.purchase.price.variance"]
        self.assertFalse(Variance._fields["variance_pct"].aggregator)
        self.assertFalse(Variance._fields["variance_avg_pct"].aggregator)

    # -------------------------------------------------------------- lateness
    def test_partial_late_receipt(self):
        order = self._order(self.company_main, self.vendor, [(self.p_late, 10, 5.0)], 15)
        line = order.order_line
        planned = fields.Datetime.now() - timedelta(days=10)
        line.date_planned = planned
        on_time = self._receive(order, 6)
        late = self._receive(order, 4)
        self.assertNotEqual(on_time, late)
        self.env.flush_all()
        self.env.cr.execute("UPDATE stock_move SET date = %s WHERE id = %s", (planned, on_time.id))
        self.env.cr.execute("UPDATE stock_move SET date = %s WHERE id = %s",
                            (planned + timedelta(days=5), late.id))
        rows = self._rows("oski.purchase.lateness", [("purchase_line_id", "=", line.id)])
        self.assertEqual(len(rows), 2)
        self.assertAlmostEqual(sum(rows.mapped("quantity")), 10.0)
        self.assertAlmostEqual(sum(rows.mapped("late_quantity")), 4.0)
        late_row = rows.filtered("is_late")
        self.assertEqual(len(late_row), 1)
        self.assertEqual(late_row.days_late, 5)
        self.assertAlmostEqual(late_row.quantity, 4.0)
        self.assertEqual(rows.filtered(lambda r: not r.is_late).days_late, 0)
        # a return to the vendor is not a receipt
        return_wiz = self.env["stock.return.picking"].with_context(
            active_id=late.picking_id.id, active_model="stock.picking").create({})
        return_wiz.product_return_moves.quantity = 1
        res = return_wiz.action_create_returns()
        returned = self.env["stock.picking"].browse(res["res_id"])
        returned.move_ids.quantity = 1
        returned.move_ids.picked = True
        returned._action_done()
        rows = self._rows("oski.purchase.lateness", [("purchase_line_id", "=", line.id)])
        self.assertEqual(len(rows), 2)

    def test_no_backorder_partial(self):
        order = self._order(self.company_main, self.vendor, [(self.p_late, 10, 5.0)], 15)
        move = self._receive(order, 6, backorder=False)
        self.assertEqual(move.state, "done")
        self.assertFalse(order.picking_ids.filtered(lambda p: p.state not in ("done", "cancel")))
        line = self._set_late(order, move, 3)
        row = self._rows("oski.purchase.lateness", [("purchase_line_id", "=", line.id)])
        self.assertEqual(len(row), 1)
        self.assertAlmostEqual(row.quantity, 6.0)
        self.assertAlmostEqual(row.late_quantity, 6.0)
        self.assertEqual(row.days_late, 3)

    def test_over_receipt(self):
        order = self._order(self.company_main, self.vendor, [(self.p_late, 10, 5.0)], 15)
        move = self._receive(order, 12)
        line = self._set_late(order, move, 0)
        row = self._rows("oski.purchase.lateness", [("purchase_line_id", "=", line.id)])
        self.assertEqual(len(row), 1)
        self.assertAlmostEqual(row.quantity, 12.0)
        self.assertAlmostEqual(row.late_quantity, 0.0)

    def test_receipt_in_box_unit(self):
        # a line bought in boxes of 12: quantities are in the reference unit
        order = self._order(self.company_main, self.vendor, [(self.p_box, 2, 120.0, self.box12)], 15)
        move = order.order_line.move_ids
        # Odoo 18 converts the receipt move to the product unit
        # (purchase_stock purchase_order_line.py:252, _adjust_uom_quantities)
        self.assertEqual(move.product_uom, self.unit)
        move = self._receive(order, 24)
        line = self._set_late(order, move, 2)
        row = self._rows("oski.purchase.lateness", [("purchase_line_id", "=", line.id)])
        self.assertAlmostEqual(row.quantity, 24.0)
        self.assertAlmostEqual(row.late_quantity, 24.0)
        # a move kept in boxes (unit not converted) is converted by the view
        self.env.cr.execute("UPDATE stock_move SET product_uom = %s, quantity = 2 WHERE id = %s",
                            (self.box12.id, move.id))
        row = self._rows("oski.purchase.lateness", [("purchase_line_id", "=", line.id)])
        self.assertAlmostEqual(row.quantity, 24.0)

    def test_previous_price_before_period(self):
        # bought 400 days ago at 8.00, then 10 days ago at 10.00: the first line of
        # the 12-month period still gets its real previous price
        self._order(self.company_main, self.vendor, [(self.p_dep, 1, 8.0)], 400)
        recent = self._order(self.company_main, self.vendor, [(self.p_dep, 1, 10.0)], 10)
        rows = self._rows("oski.purchase.price.variance", [
            ("company_id", "=", self.company_main.id), ("product_id", "=", self.p_dep.id)])
        self.assertEqual(rows.purchase_line_id, recent.order_line)
        self.assertAlmostEqual(rows.previous_price, 8.0)
        self.assertAlmostEqual(rows.variance_pct, 25.0)
        # the period average only uses lines of the period
        self.assertAlmostEqual(rows.period_avg_price, 10.0)

    def test_backlog_age_without_approval_date(self):
        order = self._order(self.company_main, self.vendor, [(self.p_gen, 1, 10.0)], 45)
        self.env.cr.execute("UPDATE purchase_order SET date_approve = NULL WHERE id = %s",
                            (order.id,))
        row = self._rows("oski.purchase.backlog", [("order_id", "=", order.id)])
        self.assertEqual(row.age_days, 45)
        self.assertEqual(row.age_bucket, "31-60")

    # --------------------------------------------------------------- backlog
    def test_refund_netted(self):
        company = self.company_main
        self.env["account.chart.template"].try_loading("generic_coa", company, install_demo=False)
        order = self._order(company, self.vendor, [(self.p_gen, 10, 3.0)], 5)
        self._receive(order, 10)
        self._bill(order, "in_invoice", 10)
        self._bill(order, "in_refund", 2)
        # a draft bill is not billed yet
        self._bill(order, "in_invoice", 5, post=False)
        row = self._rows("oski.purchase.backlog", [("order_id", "=", order.id)])
        self.assertEqual(len(row), 1)
        self.assertAlmostEqual(row.qty_received, 10.0)
        self.assertAlmostEqual(row.qty_billed, 8.0)
        self.assertAlmostEqual(row.to_receive_amount, 0.0)
        self.assertAlmostEqual(row.received_not_billed_amount, 6.0)
        self.assertAlmostEqual(row.billed_not_received_amount, 0.0)

    def test_backlog_bucket(self):
        order = self._order(self.company_main, self.vendor,
                            [(self.p_gen, 2, 10.0), (self.p_service, 1, 30.0)], 45)
        rows = self._rows("oski.purchase.backlog", [("order_id", "=", order.id)])
        goods = rows.filtered(lambda r: r.product_id == self.p_gen)
        self.assertEqual(goods.age_days, 45)
        self.assertEqual(goods.age_bucket, "31-60")
        self.assertAlmostEqual(goods.to_receive_amount, 20.0)
        self.assertAlmostEqual(goods.received_not_billed_amount, 0.0)
        # services have no receipt: no receipt columns, so no backlog row
        self.assertFalse(rows.filtered(lambda r: r.product_id == self.p_service))

    def test_billed_in_other_unit(self):
        # Odoo 18: a line bought in boxes of 12, billed in units. The billed
        # quantity is converted to the unit of the line with the relative
        # factors of the category (uom_uom.py:234, qty / from.factor * to.factor).
        company = self.company_main
        self.env["account.chart.template"].try_loading("generic_coa", company, install_demo=False)
        order = self._order(company, self.vendor, [(self.p_box, 2, 120.0, self.box12)], 5)
        self._receive(order, 24)
        line = order.order_line
        bill = self.env["account.move"].with_company(company).create({
            "move_type": "in_invoice",
            "partner_id": order.partner_id.id,
            "invoice_date": fields.Date.today(),
            "invoice_line_ids": [Command.create({
                "product_id": line.product_id.id, "quantity": 12,
                "product_uom_id": self.unit.id, "price_unit": 10.0,
                "purchase_line_id": line.id, "tax_ids": [Command.clear()],
            })],
        })
        bill.action_post()
        row = self._rows("oski.purchase.backlog", [("order_id", "=", order.id)])
        self.assertEqual(len(row), 1)
        self.assertAlmostEqual(row.qty_received, 2.0)
        self.assertAlmostEqual(row.qty_billed, 1.0)
        self.assertAlmostEqual(row.received_not_billed_amount, 120.0)
        self.assertAlmostEqual(row.billed_not_received_amount, 0.0)

    def test_locked_order_counted(self):
        # Odoo 18 keeps the "done" (Locked) state on purchase orders
        order = self._order(self.company_main, self.vendor, [(self.p_cancel, 3, 7.0)], 5)
        order.button_done()
        self.assertEqual(order.state, "done")
        for model in ("oski.purchase.abc", "oski.purchase.price.variance",
                      "oski.purchase.backlog"):
            self.assertTrue(self._rows(model, [("product_id", "=", self.p_cancel.id)]),
                            "%s ignores a locked order" % model)
        move = self._receive(order, 3)
        self._set_late(order, move, 1)
        self.assertTrue(self._rows("oski.purchase.lateness", [("order_id", "=", order.id)]))

    # ------------------------------------------------------------ cancelled
    def test_cancelled_ignored(self):
        order = self._order(self.company_main, self.vendor, [(self.p_cancel, 3, 999.0)], 5)
        moves = order.order_line.move_ids
        self.assertTrue(moves)
        order.button_cancel()
        self.assertEqual(order.state, "cancel")
        self.assertEqual(set(moves.mapped("state")), {"cancel"})
        for model in ("oski.purchase.abc", "oski.purchase.price.variance",
                      "oski.purchase.lateness", "oski.purchase.backlog"):
            self.assertFalse(self._rows(model, [("product_id", "=", self.p_cancel.id)]),
                             "%s counts a cancelled order" % model)
        rfq = self._order(self.company_main, self.vendor, [(self.p_cancel, 1, 5.0)], 5, confirm=False)
        self.assertEqual(rfq.state, "draft")
        self.assertFalse(self._rows("oski.purchase.backlog", [("order_id", "=", rfq.id)]))

    # ----------------------------------------------------------- dependency
    def test_dependency_top_share(self):
        row = self._rows("oski.purchase.dependency", [
            ("company_id", "=", self.company_dep.id), ("categ_id", "=", self.category.id)])
        self.assertEqual(len(row), 1)
        self.assertEqual(row.top_partner_id, self.v1)
        self.assertAlmostEqual(row.top_share, 75.0)
        self.assertEqual(row.vendor_count, 2)
        self.assertAlmostEqual(row.amount, 1000.0)
        Dependency = self.env["oski.purchase.dependency"]
        self.assertFalse(Dependency._fields["top_share"].aggregator)

    # -------------------------------------------------------- multi-company
    def test_company_isolation(self):
        self._receive(self.order_b, 1)
        for model in MODELS:
            rows = self._rows(model, [], user=self.manager_b)
            self.assertTrue(rows, "%s shows nothing to the manager of company B" % model)
            self.assertEqual(rows.company_id, self.company_b,
                             "%s leaks rows of another company" % model)

    # --------------------------------------------------------------- access
    def test_purchase_user_no_access(self):
        for model in MODELS:
            with self.assertRaises(AccessError):
                self.env[model].with_user(self.purchase_user).search([])
        visible = self.env["ir.ui.menu"].with_user(self.purchase_user)._visible_menu_ids()
        menu = self.env.ref("oski_purchase_analysis.menu_oski_purchase_analysis_abc")
        self.assertNotIn(menu.id, visible)
        visible_b = self.env["ir.ui.menu"].with_user(self.manager_b)._visible_menu_ids()
        self.assertIn(menu.id, visible_b)
