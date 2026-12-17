# -*- coding: utf-8 -*-
from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, TransactionCase, new_test_user, tagged


@tagged("post_install", "-at_install")
class TestPurchaseRequest(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["res.lang"]._activate_lang("en_US")
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
        cls.company = cls.env.company
        cls.Request = cls.env["oski.purchase.request"]

        def user(login, groups):
            return new_test_user(
                cls.env, login=login, groups=groups,
                company_id=cls.company.id, company_ids=[Command.set(cls.company.ids)])

        cls.user_a = user("opr_user_a", "base.group_user")
        cls.user_b = user("opr_user_b", "base.group_user")
        cls.buyer = user("opr_buyer", "base.group_user,purchase.group_purchase_manager")

        Partner = cls.env["res.partner"]
        cls.vendor_1 = Partner.create({"name": "OPR Vendor One"})
        cls.vendor_2 = Partner.create({"name": "OPR Vendor Two"})

        Product = cls.env["product.product"]

        def product(name, seller=None, price=0.0):
            vals = {"name": name, "type": "consu", "purchase_ok": True,
                    "standard_price": 1.0, "supplier_taxes_id": [Command.clear()]}
            if seller:
                vals["seller_ids"] = [Command.create({"partner_id": seller.id, "price": price})]
            return Product.create(vals)

        cls.p_1 = product("OPR Paper", cls.vendor_1, 10.0)
        cls.p_2 = product("OPR Toner", cls.vendor_1, 20.0)
        cls.p_3 = product("OPR Chair", cls.vendor_2, 5.0)
        cls.p_none = product("OPR No Vendor")

    # helpers ------------------------------------------------------------
    def _request(self, lines, user=None, **vals):
        user = user or self.user_a
        vals["line_ids"] = [Command.create(line) for line in lines]
        return self.Request.with_user(user).create(vals)

    def _approved(self, lines, user=None, **vals):
        request = self._request(lines, user=user, **vals)
        request.action_submit()
        request.with_user(self.buyer).action_approve()
        return request.with_user(self.buyer)

    def _flush(self):
        self.env.flush_all()
        self.env.invalidate_all()

    # tests --------------------------------------------------------------
    def test_flow_submit_approve_rfq(self):
        request = self._request([
            {"product_id": self.p_1.id, "product_qty": 3},
            {"product_id": self.p_2.id, "product_qty": 2},
        ])
        self.assertEqual(request.state, "draft")
        self.assertEqual(request.requested_by_id, self.user_a)
        self.assertEqual(request.line_ids[0].name, self.p_1.display_name)
        self.assertEqual(request.line_ids[0].partner_id, self.vendor_1)
        self.assertEqual(request.line_ids[0].product_uom_id, self.p_1.uom_id)

        request.action_submit()
        self.assertEqual(request.state, "submitted")
        activity = request.sudo().activity_ids
        self.assertEqual(len(activity), 1)
        self.assertTrue(activity.user_id.has_group("oski_purchase_request.group_request_approver"))

        request.with_user(self.buyer).action_approve()
        self.assertEqual(request.state, "approved")
        self.assertEqual(request.approver_id, self.buyer)
        self.assertTrue(request.approval_date)

        request.with_user(self.buyer).action_create_rfq()
        self._flush()
        orders = request.sudo().purchase_order_ids
        self.assertEqual(len(orders), 1)
        self.assertEqual(orders.partner_id, self.vendor_1)
        self.assertEqual(orders.state, "draft")
        self.assertEqual(len(orders.order_line), 2)
        self.assertIn(request.name, orders.origin)
        line_1 = orders.order_line.filtered(lambda l: l.product_id == self.p_1)
        self.assertEqual(line_1.product_qty, 3)
        self.assertEqual(line_1.price_unit, 10.0)
        self.assertEqual(request.state, "ordered")
        self.assertEqual(request.line_ids.mapped("qty_remaining"), [0.0, 0.0])
        self.assertEqual(orders.oski_request_count, 1)

    def test_two_vendors_two_rfqs(self):
        request = self._approved([
            {"product_id": self.p_1.id, "product_qty": 1},
            {"product_id": self.p_3.id, "product_qty": 4},
        ])
        request.action_create_rfq()
        orders = request.purchase_order_ids
        self.assertEqual(len(orders), 2)
        self.assertEqual(set(orders.partner_id.ids), {self.vendor_1.id, self.vendor_2.id})
        self.assertEqual(request.state, "ordered")

    def test_reuse_draft_rfq(self):
        req_1 = self._approved([{"product_id": self.p_1.id, "product_qty": 1}])
        req_1.action_create_rfq()
        req_2 = self._approved([{"product_id": self.p_2.id, "product_qty": 5}], user=self.user_b)
        req_2.action_create_rfq()
        self.assertEqual(req_1.purchase_order_ids, req_2.purchase_order_ids)
        order = req_1.purchase_order_ids
        self.assertEqual(len(order.order_line), 2)
        self.assertIn(req_1.name, order.origin)
        self.assertIn(req_2.name, order.origin)
        self.assertEqual(order.oski_request_count, 2)

    def test_line_without_vendor_blocks(self):
        request = self._approved([{"product_id": self.p_none.id, "product_qty": 2}])
        self.assertFalse(request.line_ids.partner_id)
        action = request.action_create_rfq()
        self.assertEqual(action["res_model"], "oski.purchase.request.rfq")
        self.assertFalse(request.purchase_order_ids)
        self.assertEqual(request.state, "approved")
        wizard = self.env["oski.purchase.request.rfq"].with_user(self.buyer).browse(action["res_id"])
        self.assertEqual(wizard.line_ids.request_line_id, request.line_ids)
        wizard.line_ids.partner_id = self.vendor_2
        wizard.action_confirm()
        self.assertEqual(request.line_ids.partner_id, self.vendor_2)
        self.assertEqual(request.purchase_order_ids.partner_id, self.vendor_2)
        self.assertEqual(request.state, "ordered")

    def test_free_text_line(self):
        request = self._approved([
            {"product_id": self.p_1.id, "product_qty": 1},
            {"name": "Ergonomic footrest", "product_qty": 1},
        ])
        with self.assertRaisesRegex(UserError, "Pick a product on line Ergonomic footrest"):
            request.action_create_rfq()
        self.assertFalse(request.purchase_order_ids)

    def test_rfq_cancel_reopens(self):
        request = self._approved([{"product_id": self.p_1.id, "product_qty": 3}])
        request.action_create_rfq()
        self.assertEqual(request.state, "ordered")
        order = request.purchase_order_ids
        order.button_cancel()
        self._flush()
        self.assertEqual(request.state, "approved")
        self.assertEqual(request.line_ids.qty_ordered, 0.0)
        self.assertEqual(request.line_ids.qty_remaining, 3.0)
        request.action_create_rfq()
        new_order = request.purchase_order_ids.filtered(lambda o: o.state != "cancel")
        self.assertEqual(len(new_order), 1)
        self.assertNotEqual(new_order, order)
        self.assertEqual(request.state, "ordered")

    def test_partial_qty_remaining(self):
        request = self._approved([{"product_id": self.p_1.id, "product_qty": 24}])
        request.action_create_rfq()
        po_line = request.line_ids.purchase_line_ids
        po_line.product_qty = 10
        self._flush()
        self.assertEqual(request.line_ids.qty_remaining, 14.0)
        self.assertEqual(request.state, "approved")
        # a dozen bought covers twelve units of the request line
        po_line.write({"product_uom_id": self.env.ref("uom.product_uom_dozen").id, "product_qty": 2})
        self._flush()
        self.assertEqual(request.line_ids.qty_ordered, 24.0)
        self.assertEqual(request.state, "ordered")

    def test_user_cannot_approve(self):
        request = self._request([{"product_id": self.p_1.id, "product_qty": 1}])
        request.action_submit()
        with self.assertRaises(AccessError):
            request.with_user(self.user_a).action_approve()
        with self.assertRaises(AccessError):
            request.with_user(self.user_a).action_refuse()
        request.with_user(self.buyer).action_approve()
        with self.assertRaises(AccessError):
            request.with_user(self.user_a).action_create_rfq()
        self.assertEqual(request.sudo().state, "approved")
        self.assertFalse(request.sudo().purchase_order_ids)

    def test_user_sees_only_own(self):
        req_a = self._request([{"product_id": self.p_1.id, "product_qty": 1}], user=self.user_a)
        req_b = self._request([{"product_id": self.p_1.id, "product_qty": 1}], user=self.user_b)
        seen_a = self.Request.with_user(self.user_a).search([])
        self.assertIn(req_a, seen_a)
        self.assertNotIn(req_b, seen_a)
        with self.assertRaises(AccessError):
            req_b.with_user(self.user_a).read(["name"])
        seen_buyer = self.Request.with_user(self.buyer).search([])
        self.assertIn(req_a, seen_buyer)
        self.assertIn(req_b, seen_buyer)
        # own request is read only once submitted
        req_a.action_submit()
        self.assertEqual(req_a.with_user(self.user_a).state, "submitted")
        with self.assertRaises(AccessError):
            req_a.with_user(self.user_a).write({"reason": "changed"})

    def test_refuse_and_reset(self):
        request = self._request([{"product_id": self.p_1.id, "product_qty": 1}])
        request.action_submit()
        wizard_action = request.with_user(self.buyer).action_refuse()
        wizard = self.env[wizard_action["res_model"]].with_user(self.buyer).with_context(
            wizard_action["context"]).create({"reason": "Budget closed"})
        wizard.action_confirm()
        self.assertEqual(request.state, "refused")
        self.assertEqual(request.refuse_reason, "Budget closed")
        request.with_user(self.user_a).action_draft()
        self.assertEqual(request.state, "draft")
        self.assertFalse(request.refuse_reason)

    def test_sequence_and_company(self):
        Company = self.env["res.company"]
        comp_x = Company.create({"name": "OPR Company X"})
        comp_y = Company.create({"name": "OPR Company Y"})

        def make(company):
            return self.Request.with_company(company).create({
                "company_id": company.id,
                "line_ids": [Command.create({"name": "Pens", "product_qty": 1})],
            })

        x_1, x_2, y_1 = make(comp_x), make(comp_x), make(comp_y)
        self.assertTrue(x_1.name.startswith("PR/"))
        self.assertTrue(x_1.name.endswith("/00001"))
        self.assertTrue(x_2.name.endswith("/00002"))
        self.assertTrue(y_1.name.endswith("/00001"))
        self.assertEqual(y_1.company_id, comp_y)
        self.assertEqual(y_1.line_ids.company_id, comp_y)
        # a user of the main company does not see requests of company Y
        self.assertNotIn(y_1, self.Request.with_user(self.buyer).search([]))

    def test_form_view_fills_line(self):
        with Form(self.Request.with_user(self.user_a)) as form:
            with form.line_ids.new() as line:
                line.product_id = self.p_3
                line.product_qty = 2
        request = form.record
        self.assertEqual(request.line_ids.name, self.p_3.display_name)
        self.assertEqual(request.line_ids.partner_id, self.vendor_2)
        self.assertEqual(request.state, "draft")
