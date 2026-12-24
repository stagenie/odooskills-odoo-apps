# -*- coding: utf-8 -*-
from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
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
        self.assertEqual(request.line_ids[0].product_uom_id, self.p_1.uom_po_id)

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

    def test_line_unit_purchase_uom(self):
        # Odoo 18: products have a purchase unit (uom_po_id); the request line
        # and the RFQ line use it
        dozen = self.env.ref("uom.product_uom_dozen")
        product = self.env["product.product"].create({
            "name": "OPR Eggs", "type": "consu", "purchase_ok": True,
            "uom_po_id": dozen.id,
            "seller_ids": [Command.create({"partner_id": self.vendor_1.id, "price": 4.0})]})
        request = self._approved([{"product_id": product.id, "product_qty": 3}])
        self.assertEqual(request.line_ids.product_uom_id, dozen)
        request.action_create_rfq()
        po_line = request.line_ids.purchase_line_ids
        self.assertEqual(po_line.product_uom, dozen)
        self.assertEqual(po_line.product_qty, 3)
        self.assertEqual(request.state, "ordered")

    def test_line_unit_other_category_refused(self):
        # Odoo 18: units have categories and cannot be converted across them
        kg = self.env.ref("uom.product_uom_kgm")
        with self.assertRaisesRegex(ValidationError, "OPR Paper.*same category"):
            self._request([{"product_id": self.p_1.id, "product_qty": 1, "product_uom_id": kg.id}])
        request = self._request([{"product_id": self.p_1.id, "product_qty": 1}])
        with self.assertRaises(ValidationError):
            request.line_ids.write({"product_uom_id": kg.id})
        # a free-text line has no product unit to compare with
        free = self._request([{"name": "Sand", "product_qty": 5, "product_uom_id": kg.id}])
        self.assertEqual(free.line_ids.product_uom_id, kg)
        self.assertEqual(request.line_ids.product_uom_category_id, self.p_1.uom_id.category_id)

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
        po_line.write({"product_uom": self.env.ref("uom.product_uom_dozen").id, "product_qty": 2})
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

    # fix round 1 ----------------------------------------------------------
    def test_user_cannot_write_state_rpc(self):
        request = self._request([{"product_id": self.p_1.id, "product_qty": 1}])
        as_user = request.with_user(self.user_a)
        with self.assertRaises(AccessError):
            as_user.write({"state": "approved"})
        with self.assertRaises(AccessError):
            as_user.write({"approver_id": self.buyer.id})
        with self.assertRaises(AccessError):
            self.Request.with_user(self.user_a).create({
                "state": "approved",
                "line_ids": [Command.create({"product_id": self.p_1.id, "product_qty": 1})],
            })
        self.assertEqual(request.state, "draft")
        # the buttons still work for the requester
        as_user.write({"reason": "Needed for the new office"})
        as_user.action_submit()
        self.assertEqual(as_user.state, "submitted")
        with self.assertRaises(AccessError):
            as_user.write({"state": "draft"})
        with self.assertRaises(AccessError):
            as_user.action_cancel()
        draft = self._request([{"product_id": self.p_1.id, "product_qty": 1}])
        draft.action_cancel()
        self.assertEqual(draft.state, "cancelled")
        draft.action_draft()
        self.assertEqual(draft.state, "draft")
        # another user's request cannot be submitted through the button
        other = self._request([{"product_id": self.p_1.id, "product_qty": 1}], user=self.user_b)
        with self.assertRaises(AccessError):
            other.with_user(self.user_a).action_submit()

    def test_user_cannot_move_line(self):
        approved = self._approved([{"product_id": self.p_1.id, "product_qty": 1}])
        draft = self._request([{"product_id": self.p_2.id, "product_qty": 7}])
        line = draft.line_ids.with_user(self.user_a)
        with self.assertRaises(AccessError):
            line.write({"request_id": approved.id})
        # lines of a submitted request are frozen for the requester
        submitted = self._request([{"product_id": self.p_1.id, "product_qty": 1}])
        submitted.action_submit()
        with self.assertRaises(AccessError):
            submitted.line_ids.with_user(self.user_a).write({"product_qty": 50})
        self.assertEqual(approved.line_ids.product_qty, 1)
        self.assertEqual(len(approved.line_ids), 1)

    def test_rfq_vendor_fiscal_position(self):
        Tax = self.env["account.tax"]
        tax_domestic = Tax.create({
            "name": "OPR Purchase 15", "amount": 15, "type_tax_use": "purchase",
            "company_id": self.company.id})
        fpos = self.env["account.fiscal.position"].create({
            "name": "OPR Exempt", "company_id": self.company.id})
        tax_exempt = Tax.create({
            "name": "OPR Purchase 0", "amount": 0, "type_tax_use": "purchase",
            "company_id": self.company.id})
        # Odoo 18: tax mapping lines on the fiscal position
        fpos.tax_ids = [Command.create({"tax_src_id": tax_domestic.id, "tax_dest_id": tax_exempt.id})]
        term = self.env.ref("account.account_payment_term_immediate")
        vendor = self.env["res.partner"].create({
            "name": "OPR Foreign Vendor",
            "property_account_position_id": fpos.id,
            "property_supplier_payment_term_id": term.id,
        })
        product = self.env["product.product"].create({
            "name": "OPR Taxed", "type": "consu", "purchase_ok": True,
            "supplier_taxes_id": [Command.set(tax_domestic.ids)],
            "seller_ids": [Command.create({"partner_id": vendor.id, "price": 8.0})],
        })
        request = self._approved([{"product_id": product.id, "product_qty": 1}])
        request.action_create_rfq()
        order = request.purchase_order_ids
        self.assertEqual(order.fiscal_position_id, fpos)
        self.assertEqual(order.payment_term_id, term)
        self.assertEqual(order.user_id, self.buyer)
        self.assertEqual(order.order_line.taxes_id, tax_exempt)
        self.assertEqual(order.order_line.price_unit, 8.0)

    def test_cancel_refuse_with_live_rfq(self):
        request = self._approved([
            {"product_id": self.p_1.id, "product_qty": 1},
            {"product_id": self.p_3.id, "product_qty": 1},
        ])
        request.action_create_rfq()
        order = request.purchase_order_ids.filtered(lambda o: o.partner_id == self.vendor_1)
        with self.assertRaisesRegex(UserError, "Cancel RFQ .*%s.* first" % order.name):
            request.action_cancel()
        with self.assertRaisesRegex(UserError, "Cancel RFQ"):
            request.action_refuse()
        request.purchase_order_ids.button_cancel()
        self._flush()
        self.assertEqual(request.state, "approved")
        request.action_cancel()
        self.assertEqual(request.state, "cancelled")

    def test_reapprove_with_open_rfq_is_ordered(self):
        request = self._approved([{"product_id": self.p_1.id, "product_qty": 2}])
        request.action_create_rfq()
        order = request.purchase_order_ids
        order.button_cancel()
        self._flush()
        self.assertEqual(request.state, "approved")
        wizard_action = request.action_refuse()
        self.env[wizard_action["res_model"]].with_user(self.buyer).with_context(
            wizard_action["context"]).create({"reason": "Wrong vendor"}).action_confirm()
        # the buyer revives the RFQ while the request is refused
        order.button_draft()
        self._flush()
        self.assertEqual(request.state, "refused")
        request.with_user(self.user_a).action_draft()
        request.with_user(self.user_a).action_submit()
        request.action_approve()
        self.assertEqual(request.state, "ordered")

    def test_old_time_zone_name(self):
        """Chrome says Asia/Calcutta for India, recent servers only know Asia/Kolkata. NZ was a day too late."""
        wanted = fields.Date.to_date("2027-01-15")
        for tz in ("Asia/Calcutta", "NZ"):
            self.user_a.tz = tz
            request = self._request([{"product_id": self.p_1.id, "product_qty": 1}])
            local = fields.Datetime.context_timestamp(
                request.with_context(tz=tz), request._oski_planned_datetime(wanted))
            self.assertEqual((local.date(), local.hour), (wanted, 12), tz)

    # fix round 2 ----------------------------------------------------------
    def test_date_planned_requester_timezone(self):
        from datetime import date
        from zoneinfo import ZoneInfo
        wanted = date(2027, 1, 15)
        for tz in ("Europe/Paris", "America/New_York"):
            requester = new_test_user(
                self.env, login="opr_tz_%s" % tz.split("/")[1].lower(), groups="base.group_user",
                tz=tz, company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
            request = self._approved(
                [{"product_id": self.p_1.id, "product_qty": 1}], user=requester, date_wanted=wanted)
            request.action_create_rfq()
            po_line = request.line_ids.purchase_line_ids
            local = po_line.date_planned.replace(tzinfo=ZoneInfo("UTC")).astimezone(ZoneInfo(tz))
            self.assertEqual(local.date(), wanted, tz)
            self.assertEqual(local.hour, 12, tz)
            # next request goes to a new RFQ only if this one is gone
            request.purchase_order_ids.button_cancel()

    def test_creation_message(self):
        request = self._request([{"product_id": self.p_1.id, "product_qty": 1}])
        self.assertEqual(request._creation_message(), "Purchase request created")
        bodies = " ".join(request.sudo().message_ids.mapped("body"))
        self.assertIn("Purchase request created", bodies)

    def test_rfq_buyer_from_vendor(self):
        vendor_buyer = new_test_user(
            self.env, login="opr_vendor_buyer", groups="base.group_user,purchase.group_purchase_user",
            company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        vendor = self.env["res.partner"].create({"name": "OPR Vendor Buyer", "buyer_id": vendor_buyer.id})
        product = self.env["product.product"].create({
            "name": "OPR Bought", "type": "consu", "purchase_ok": True,
            "seller_ids": [Command.create({"partner_id": vendor.id, "price": 3.0})]})
        request = self._approved([{"product_id": product.id, "product_qty": 1}])
        request.action_create_rfq()
        self.assertEqual(request.purchase_order_ids.user_id, vendor_buyer)

    def test_requester_and_name_protected(self):
        Request = self.Request.with_user(self.user_a)
        with self.assertRaises(AccessError):
            Request.create({"requested_by_id": self.user_b.id,
                            "line_ids": [Command.create({"name": "Pens", "product_qty": 1})]})
        with self.assertRaises(AccessError):
            Request.create({"name": "MY-OWN-NUMBER",
                            "line_ids": [Command.create({"name": "Pens", "product_qty": 1})]})
        own = Request.create({"requested_by_id": self.user_a.id,
                              "line_ids": [Command.create({"name": "Pens", "product_qty": 1})]})
        self.assertTrue(own.name.startswith("PR/"))
        with self.assertRaises(AccessError):
            own.write({"requested_by_id": self.user_b.id})
        with self.assertRaises(AccessError):
            own.write({"name": "PR/OTHER"})
        # an approver may request on behalf of someone
        on_behalf = self.Request.with_user(self.buyer).create({
            "requested_by_id": self.user_b.id,
            "line_ids": [Command.create({"name": "Pens", "product_qty": 1})]})
        self.assertEqual(on_behalf.requested_by_id, self.user_b)
