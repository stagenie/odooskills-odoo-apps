# -*- coding: utf-8 -*-
from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged("post_install", "-at_install")
class TestSaleAnalysis(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Company = cls.env["res.company"]
        cls.company_main = Company.create({"name": "OSA Main"})
        cls.company_abc = Company.create({"name": "OSA ABC"})
        cls.company_rfm = Company.create({"name": "OSA RFM"})
        cls.company_b = Company.create({"name": "OSA B"})

        Product = cls.env["product.product"]

        def product(name, ptype="consu"):
            return Product.create({
                "name": name, "type": ptype, "list_price": 1.0, "taxes_id": [(5, 0, 0)],
            })

        cls.p_a = product("OSA Product A")
        cls.p_b = product("OSA Product B")
        cls.p_c = product("OSA Product C")
        cls.p_gen = product("OSA Generic")
        cls.p_service = product("OSA Service", "service")
        cls.p_cancel = product("OSA Cancelled Only")

        Partner = cls.env["res.partner"]
        cls.salesman = new_test_user(
            cls.env, login="osa_salesman", groups="sales_team.group_sale_salesman",
            company_id=cls.company_main.id, company_ids=[(6, 0, cls.company_main.ids)])

        # ABC: three products 800 / 150 / 50 in a dedicated company
        cls.abc_customer = Partner.create({"name": "OSA ABC Customer"})
        cls._order(cls.company_abc, cls.abc_customer,
                   [(cls.p_a, 1, 800.0), (cls.p_b, 1, 150.0), (cls.p_c, 1, 50.0)], 10)

        # RFM: five customers, from very active and recent to one old order
        cls.rfm = {}
        plan = {
            "c1": [5, 10, 15, 20, 25],
            "c2": [30, 40, 50, 60],
            "c3": [100, 110, 120],
            "c4": [200, 210],
            "c5": [400],
        }
        for key, days in plan.items():
            partner = Partner.create({"name": "OSA RFM %s" % key})
            cls.rfm[key] = partner
            for d in days:
                cls._order(cls.company_rfm, partner, [(cls.p_gen, 1, 100.0)], d)

        # Dormant: one order every 30 days, the last one 90 days ago
        cls.dormant_partner = Partner.create({"name": "OSA Dormant"})
        for d in (150, 120, 90):
            cls._order(cls.company_main, cls.dormant_partner, [(cls.p_gen, 1, 10.0)], d)
        cls.single_partner = Partner.create({"name": "OSA Single"})
        cls._order(cls.company_main, cls.single_partner, [(cls.p_gen, 1, 10.0)], 300)

        # Backlog: order 45 days old, nothing delivered
        cls.backlog_partner = Partner.create({"name": "OSA Backlog"})
        cls.backlog_order = cls._order(
            cls.company_main, cls.backlog_partner,
            [(cls.p_gen, 2, 10.0), (cls.p_service, 1, 30.0)], 45)

        # Conversion: 4 quotations by the salesman, 1 confirmed
        cls.conv_partner = Partner.create({"name": "OSA Conversion"})
        cls.conv_orders = cls.env["sale.order"]
        for i in range(4):
            cls.conv_orders |= cls._order(
                cls.company_main, cls.conv_partner, [(cls.p_gen, 1, 5.0)], None,
                confirm=(i == 0), user=cls.salesman)

        # Cancelled: two confirmed orders and a cancelled one, evenly spaced
        cls.cancel_partner = Partner.create({"name": "OSA Cancel"})
        cls._order(cls.company_main, cls.cancel_partner, [(cls.p_gen, 1, 10.0)], 150)
        cls._order(cls.company_main, cls.cancel_partner, [(cls.p_gen, 1, 10.0)], 120)
        cls.cancelled_order = cls._order(
            cls.company_main, cls.cancel_partner, [(cls.p_cancel, 1, 999.0)], 90)
        cls.cancelled_order._action_cancel()

        # RFM ties: 7 one-order customers, same date and amount (70 %),
        # and 3 repeat customers
        cls.company_ties = Company.create({"name": "OSA Ties"})
        cls.tie_partners = Partner.browse()
        for i in range(7):
            partner = Partner.create({"name": "OSA Tie %s" % i})
            cls.tie_partners |= partner
            cls._order(cls.company_ties, partner, [(cls.p_gen, 1, 100.0)], 30)
        for n_orders in (2, 3, 4):
            partner = Partner.create({"name": "OSA Repeat %s" % n_orders})
            for d in range(n_orders):
                cls._order(cls.company_ties, partner, [(cls.p_gen, 1, 100.0)], 5 + 10 * d)

        # Company B: one order, seen by its own sales manager only
        cls.b_partner = Partner.create({"name": "OSA B Customer"})
        cls._order(cls.company_b, cls.b_partner, [(cls.p_gen, 1, 70.0)], 5)
        cls.manager_b = new_test_user(
            cls.env, login="osa_manager_b", groups="sales_team.group_sale_manager",
            company_id=cls.company_b.id, company_ids=[(6, 0, cls.company_b.ids)])

        cls.env.flush_all()

    @classmethod
    def _order(cls, company, partner, lines, days_ago, confirm=True, user=None):
        vals = {
            "partner_id": partner.id,
            "company_id": company.id,
            "order_line": [
                (0, 0, {"product_id": p.id, "product_uom_qty": qty, "price_unit": price,
                        "tax_ids": [(5, 0, 0)]})
                for p, qty, price in lines
            ],
        }
        if user:
            vals["user_id"] = user.id
        order = cls.env["sale.order"].with_company(company).create(vals)
        if confirm:
            order.action_confirm()
        if days_ago is not None:
            when = fields.Datetime.now() - timedelta(days=days_ago)
            cls.env.flush_all()
            cls.env.cr.execute(
                "UPDATE sale_order SET date_order = %s, create_date = %s WHERE id = %s",
                (when, when, order.id))
            order.invalidate_recordset(["date_order", "create_date"])
        return order

    def _rows(self, model, domain, user=None):
        # views are computed by SQL: flush pending writes, drop cached view rows
        self.env.flush_all()
        self.env.invalidate_all()
        records = self.env[model].with_user(user) if user else self.env[model]
        return records.search(domain)

    # ------------------------------------------------------------------ ABC
    def test_abc_classes(self):
        rows = self._rows("oski.sale.abc", [
            ("company_id", "=", self.company_abc.id), ("dimension", "=", "product")])
        by_product = {r.product_id: r for r in rows}
        self.assertEqual(len(rows), 3)
        self.assertAlmostEqual(by_product[self.p_a].amount, 800.0)
        self.assertAlmostEqual(by_product[self.p_a].share, 80.0)
        self.assertAlmostEqual(by_product[self.p_b].cumulative_share, 95.0)
        self.assertEqual(by_product[self.p_a].abc_class, "A")
        self.assertEqual(by_product[self.p_b].abc_class, "B")
        self.assertEqual(by_product[self.p_c].abc_class, "C")
        customer = self._rows("oski.sale.abc", [
            ("company_id", "=", self.company_abc.id), ("dimension", "=", "customer")])
        self.assertEqual(customer.partner_id, self.abc_customer)
        # a single customer with 100 % of the sales is class A, not C
        self.assertEqual(customer.abc_class, "A")

    def test_abc_period(self):
        self.company_abc.oski_sale_period_months = 1
        self.env.cr.execute(
            "UPDATE sale_order SET date_order = date_order - interval '60 days' "
            "WHERE company_id = %s", (self.company_abc.id,))
        self.env.invalidate_all()
        rows = self._rows("oski.sale.abc", [("company_id", "=", self.company_abc.id)])
        self.assertFalse(rows)

    # ------------------------------------------------------------------ RFM
    def test_rfm_champion_and_lost(self):
        rows = self._rows("oski.sale.rfm", [("company_id", "=", self.company_rfm.id)])
        by_partner = {r.partner_id: r for r in rows}
        self.assertEqual(len(rows), 5)
        c1 = by_partner[self.rfm["c1"]]
        self.assertEqual(c1.frequency, 5)
        self.assertAlmostEqual(c1.monetary, 500.0)
        self.assertEqual(c1.recency_days, 5)
        self.assertEqual((c1.r_score, c1.f_score, c1.m_score), (5, 5, 5))
        self.assertEqual(c1.segment, "champions")
        c5 = by_partner[self.rfm["c5"]]
        self.assertEqual((c5.r_score, c5.f_score), (1, 1))
        self.assertEqual(c5.segment, "lost")

    def test_rfm_ties_equal_scores(self):
        rows = self._rows("oski.sale.rfm", [("partner_id", "in", self.tie_partners.ids)])
        self.assertEqual(len(rows), 7)
        scores = {(r.r_score, r.f_score, r.m_score, r.segment) for r in rows}
        self.assertEqual(len(scores), 1, "equal customers got different scores: %s" % scores)
        self.assertEqual(rows[0].f_score, 1)
        self.assertNotIn(rows[0].segment, ("loyal", "champions"))
        # the most frequent customer still tops the frequency scale
        top = self._rows("oski.sale.rfm", [
            ("company_id", "=", self.company_ties.id), ("frequency", "=", 4)])
        self.assertEqual(top.f_score, 5)

    # -------------------------------------------------------------- dormant
    def test_single_order_not_dormant(self):
        rows = self._rows("oski.sale.dormant", [("partner_id", "=", self.single_partner.id)])
        self.assertFalse(rows)
        # regular recent buyer (every 5 days, last 5 days ago) is not dormant either
        rows = self._rows("oski.sale.dormant", [("partner_id", "=", self.rfm["c1"].id)])
        self.assertFalse(rows)

    def test_dormant_detected(self):
        row = self._rows("oski.sale.dormant", [("partner_id", "=", self.dormant_partner.id)])
        self.assertEqual(len(row), 1)
        self.assertEqual(row.company_id, self.company_main)
        self.assertEqual(row.order_count, 3)
        self.assertAlmostEqual(row.avg_interval_days, 30.0, places=1)
        self.assertEqual(row.days_since_last, 90)
        self.assertAlmostEqual(row.ratio, 3.0, places=1)
        # a higher factor hides the row without rebuilding the view
        self.company_main.oski_sale_dormant_factor = 4.0
        row = self._rows("oski.sale.dormant", [("partner_id", "=", self.dormant_partner.id)])
        self.assertFalse(row)

    # -------------------------------------------------------------- backlog
    def test_backlog_bucket(self):
        rows = self._rows("oski.sale.backlog", [("order_id", "=", self.backlog_order.id)])
        goods = rows.filtered(lambda r: r.product_id == self.p_gen)
        service = rows.filtered(lambda r: r.product_id == self.p_service)
        self.assertEqual(goods.age_days, 45)
        self.assertEqual(goods.age_bucket, "31-60")
        self.assertAlmostEqual(goods.qty_to_deliver, 2.0)
        self.assertAlmostEqual(goods.qty_to_invoice, 2.0)
        self.assertAlmostEqual(goods.amount_to_invoice, 20.0)
        self.assertEqual(goods.currency_id, self.backlog_order.currency_id)
        # services are never "to deliver", but still to invoice
        self.assertAlmostEqual(service.qty_to_deliver, 0.0)
        self.assertAlmostEqual(service.amount_to_invoice, 30.0)

    # ----------------------------------------------------------- conversion
    def test_conversion_rate(self):
        row = self._rows("oski.sale.conversion", [
            ("company_id", "=", self.company_main.id), ("user_id", "=", self.salesman.id)])
        self.assertEqual(len(row), 1)
        self.assertEqual(row.quotations, 4)
        self.assertEqual(row.confirmed, 1)
        self.assertAlmostEqual(row.rate, 25.0)
        self.assertEqual(row.expired, 0)
        draft = self.conv_orders.filtered(lambda o: o.state == "draft")[:1]
        draft.validity_date = fields.Date.today() - timedelta(days=1)
        row = self._rows("oski.sale.conversion", [
            ("company_id", "=", self.company_main.id), ("user_id", "=", self.salesman.id)])
        self.assertEqual(row.expired, 1)

    def test_conversion_rate_not_averaged(self):
        Conversion = self.env["oski.sale.conversion"]
        self.assertFalse(Conversion._fields["rate"].aggregator)
        self.assertFalse(Conversion._fields["avg_days_to_confirm"].aggregator)
        arch = Conversion.get_view(view_type="graph")["arch"]
        self.assertNotIn('name="rate"', arch)
        self.assertIn('name="confirmed"', arch)
        pivot = Conversion.get_view(view_type="pivot")["arch"]
        self.assertNotIn('name="rate"', pivot)
        groups = Conversion.formatted_read_group(
            [("company_id", "=", self.company_main.id)], ["user_id"], ["quotations:sum"])
        self.assertTrue(groups)

    # ------------------------------------------------------------ cancelled
    def test_cancelled_excluded(self):
        abc = self._rows("oski.sale.abc", [("product_id", "=", self.p_cancel.id)])
        self.assertFalse(abc)
        rfm = self._rows("oski.sale.rfm", [("partner_id", "=", self.cancel_partner.id)])
        self.assertEqual(rfm.frequency, 2)
        self.assertAlmostEqual(rfm.monetary, 20.0)
        # three orders 30 days apart, but one cancelled: only two count, not dormant
        dormant = self._rows("oski.sale.dormant", [("partner_id", "=", self.cancel_partner.id)])
        self.assertFalse(dormant)
        backlog = self._rows("oski.sale.backlog", [("order_id", "=", self.cancelled_order.id)])
        self.assertFalse(backlog)
        # draft quotations never reach ABC / RFM / backlog
        backlog = self._rows("oski.sale.backlog", [("order_id", "in", self.conv_orders.ids)])
        self.assertEqual(len(backlog), 1)

    # -------------------------------------------------------- multi-company
    def test_company_isolation(self):
        for model in ("oski.sale.abc", "oski.sale.rfm", "oski.sale.backlog",
                      "oski.sale.conversion", "oski.sale.dormant"):
            rows = self._rows(model, [], user=self.manager_b)
            self.assertEqual(rows.company_id - self.company_b, self.env["res.company"],
                             "%s leaks rows of another company" % model)
        rfm = self._rows("oski.sale.rfm", [], user=self.manager_b)
        self.assertEqual(rfm.partner_id, self.b_partner)

    # --------------------------------------------------------------- access
    def test_salesman_no_menu(self):
        for model in ("oski.sale.abc", "oski.sale.rfm", "oski.sale.dormant",
                      "oski.sale.backlog", "oski.sale.conversion"):
            with self.assertRaises(AccessError):
                self.env[model].with_user(self.salesman).search([])
        visible = self.env["ir.ui.menu"].with_user(self.salesman)._visible_menu_ids()
        menu = self.env.ref("oski_sale_analysis.menu_oski_sale_analysis_abc")
        self.assertNotIn(menu.id, visible)
        visible_b = self.env["ir.ui.menu"].with_user(self.manager_b)._visible_menu_ids()
        self.assertIn(menu.id, visible_b)
