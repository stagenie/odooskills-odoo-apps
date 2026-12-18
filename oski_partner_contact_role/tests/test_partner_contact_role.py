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
            "group_ids": [(6, 0, [cls.env.ref("base.group_user").id])],
        })

    def test_default_roles_loaded(self):
        names = set(self.Role.search([]).mapped("name"))
        for name in ("Decision maker", "Billing", "Purchasing", "Technical", "Delivery"):
            self.assertIn(name, names)

    def test_unique_name(self):
        with self.assertRaises(ValidationError):
            self.Role.create({"name": "billing"})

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
        # the selector domain used by the form view hides it as well
        self.assertNotIn(self.billing, self.Role.search([("active", "=", True)]))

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
            "group_ids": [(6, 0, [self.env.ref("base.group_user").id,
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
