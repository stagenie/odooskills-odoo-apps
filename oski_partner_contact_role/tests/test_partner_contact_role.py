# -*- coding: utf-8 -*-
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tools import mute_logger


@tagged("post_install", "-at_install")
class TestPartnerContactRole(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["res.lang"]._activate_lang("en_US")
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
        cls.Role = cls.env["oski.partner.role"]
        cls.Partner = cls.env["res.partner"]
        cls.billing = cls.env.ref("oski_partner_contact_role.role_billing")
        cls.buyer = cls.env.ref("oski_partner_contact_role.role_purchasing")
        cls.company = cls.Partner.create({"name": "Role Co", "is_company": True})
        cls.alice = cls.Partner.create({
            "name": "Alice Role", "parent_id": cls.company.id,
            "oski_role_ids": [(6, 0, cls.billing.ids)]})
        cls.bob = cls.Partner.create({
            "name": "Bob Role", "parent_id": cls.company.id,
            "oski_role_ids": [(6, 0, cls.buyer.ids)]})
        cls.plain_user = cls.env["res.users"].with_context(no_reset_password=True).create({
            "name": "Plain Role User", "login": "plain_role_user",
            "email": "plain_role@example.com",
            "groups_id": [(6, 0, [cls.env.ref("base.group_user").id])],
        })

    def test_default_roles_loaded(self):
        names = set(self.Role.search([]).mapped("name"))
        for name in ("Decision maker", "Billing", "Purchasing", "Technical", "Delivery"):
            self.assertIn(name, names)

    def test_unique_name(self):
        with self.assertRaises(ValidationError):
            self.Role.create({"name": "billing"})
        self.Role.create({"name": "Sales_Ops"})
        self.assertTrue(self.Role.create({"name": "SalesXOps"}))
        with self.assertRaises(ValidationError):
            self.Role.create({"name": "sales_ops"})

    def test_filter_by_role(self):
        found = self.Partner.search([("oski_role_ids", "in", self.billing.ids),
                                     ("parent_id", "=", self.company.id)])
        self.assertEqual(found, self.alice)
        grouped = self.Partner._read_group(
            [("parent_id", "=", self.company.id)], ["oski_role_ids"], ["__count"])
        self.assertEqual({r.id for r, _c in grouped}, {self.billing.id, self.buyer.id})

    def test_archived_role_kept_on_partner(self):
        self.billing.active = False
        self.assertEqual(self.alice.oski_role_ids, self.billing)
        selectable = self.Role.search([])
        self.assertNotIn(self.billing, selectable)
        arch = self.Partner.get_views([(False, "form")])["views"]["form"]["arch"]
        self.assertIn("[('active', '=', True)]", arch)

    def test_plain_user_reads_not_creates(self):
        Role = self.Role.with_user(self.plain_user)
        self.assertIn(self.billing, Role.search([]))
        self.assertEqual(Role.browse(self.billing.id).name, "Billing")
        with self.assertRaises(AccessError), mute_logger("odoo.models.unlink", "odoo.addons.base.models.ir_model"):
            Role.create({"name": "Sneaky"})
        with self.assertRaises(AccessError), mute_logger("odoo.addons.base.models.ir_model"):
            self.billing.with_user(self.plain_user).write({"name": "X"})
        manager = self.env["res.users"].with_context(no_reset_password=True).create({
            "name": "Contact Manager", "login": "contact_role_mgr",
            "email": "mgr_role@example.com",
            "groups_id": [(6, 0, [self.env.ref("base.group_user").id,
                                  self.env.ref("base.group_partner_manager").id])],
        })
        self.assertTrue(self.Role.with_user(manager).create({"name": "Legal"}))

    def test_partner_form_opens_for_plain_user(self):
        Partner = self.Partner.with_user(self.plain_user)
        for partner in (self.company, self.alice):
            views = Partner.browse(partner.id).get_views([(False, "form"), (False, "list"), (False, "search")])
            self.assertIn("oski_role_ids", views["views"]["form"]["arch"])
            data = Partner.browse(partner.id).read(["name", "oski_role_ids", "child_ids"])
            self.assertTrue(data)
        self.assertEqual(Partner.browse(self.alice.id).oski_role_ids.mapped("name"), ["Billing"])

    def test_role_deleted_while_used(self):
        manager = self.env["res.users"].with_context(no_reset_password=True).create({
            "name": "Contact Manager 2", "login": "contact_role_mgr2",
            "email": "mgr2_role@example.com",
            "groups_id": [(6, 0, [self.env.ref("base.group_user").id,
                                  self.env.ref("base.group_partner_manager").id])],
        })
        self.billing.with_user(manager).unlink()
        self.assertFalse(self.alice.oski_role_ids)
        self.assertEqual(self.bob.oski_role_ids, self.buyer)

    def test_menu_for_partner_manager(self):
        manager = self.env["res.users"].with_context(no_reset_password=True).create({
            "name": "Contact Manager 3", "login": "contact_role_mgr3",
            "email": "mgr3_role@example.com",
            "groups_id": [(6, 0, [self.env.ref("base.group_user").id,
                                  self.env.ref("base.group_partner_manager").id])],
        })
        menu = self.env.ref("oski_partner_contact_role.oski_partner_role_menu")
        visible = self.env["ir.ui.menu"].with_user(manager)._visible_menu_ids()
        self.assertIn(menu.id, visible)
        self.assertNotIn(menu.id, self.env["ir.ui.menu"].with_user(self.plain_user)._visible_menu_ids())
        action = self.env.ref("oski_partner_contact_role.oski_partner_role_action")
        self.assertEqual(action.res_model, "oski.partner.role")
        self.assertEqual(menu.action, action)
        self.assertTrue(self.Role.with_user(manager).get_views([(False, "list")]))
        self.assertTrue(self.Role.with_user(manager).search([]))
