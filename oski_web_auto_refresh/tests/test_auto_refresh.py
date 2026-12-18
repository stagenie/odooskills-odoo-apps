# -*- coding: utf-8 -*-
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestAutoRefresh(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["res.lang"]._activate_lang("en_US")
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
        cls.action = cls.env["ir.actions.act_window"].create({
            "name": "Test partners",
            "res_model": "res.partner",
        })

    def test_default_is_off(self):
        self.assertEqual(self.action.oski_auto_refresh_seconds, 0)

    def test_interval_constraint(self):
        for ok in (0, 10, 30, 3600):
            self.action.oski_auto_refresh_seconds = ok
            self.assertEqual(self.action.oski_auto_refresh_seconds, ok)
        for bad in (1, 5, 9, -10):
            with self.assertRaises(ValidationError, msg=f"{bad} must be refused"):
                self.action.oski_auto_refresh_seconds = bad
                self.action.flush_recordset()

    def test_field_sent_to_client(self):
        self.assertIn("oski_auto_refresh_seconds", self.env["ir.actions.act_window"]._get_readable_fields())
        self.action.oski_auto_refresh_seconds = 20
        data = self.action._get_action_dict()
        self.assertEqual(data["oski_auto_refresh_seconds"], 20)

    def test_non_admin_cannot_write(self):
        user = self.env["res.users"].create({
            "name": "Plain user",
            "login": "oski_plain_refresh",
            "groups_id": [(6, 0, [self.env.ref("base.group_user").id])],
        })
        action = self.action.with_user(user)
        with self.assertRaises(AccessError):
            action.write({"oski_auto_refresh_seconds": 30})

    def test_menu_without_debug_for_admin_only(self):
        menu = self.env.ref("oski_web_auto_refresh.menu_oski_auto_refresh")
        self.assertEqual(menu.parent_id, self.env.ref("base.menu_administration"))
        self.assertEqual(menu.groups_id, self.env.ref("base.group_system"))
        self.assertEqual(menu.action._name, "ir.actions.act_window")

    def test_admin_list_only_sets_seconds(self):
        from lxml import etree
        view = self.env.ref("oski_web_auto_refresh.view_oski_auto_refresh_list")
        arch = etree.fromstring(view.arch_db)
        self.assertEqual(arch.get("create"), "0")
        self.assertEqual(arch.get("delete"), "0")
        for name in ("name", "res_model"):
            self.assertEqual(arch.find(f"field[@name='{name}']").get("readonly"), "1", name)
        self.assertIsNone(arch.find("field[@name='oski_auto_refresh_seconds']").get("readonly"))
