# -*- coding: utf-8 -*-
from odoo import Command
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged("post_install", "-at_install")
class TestPartnerRefSequence(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["res.lang"]._activate_lang("en_US")
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
        cls.Partner = cls.env["res.partner"]
        cls.seq = cls.env["ir.sequence"].search(
            [("code", "=", "oski.partner.ref"), ("company_id", "=", False)])

    def test_sequence_data(self):
        self.assertEqual(len(self.seq), 1)
        self.assertEqual(self.seq.prefix, "C")
        self.assertEqual(self.seq.padding, 5)

    def test_reference_column_in_contact_list(self):
        arch = self.Partner.get_view(self.env.ref("base.view_partner_tree").id, "list")["arch"]
        self.assertIn('name="ref"', arch)

    def test_company_gets_code(self):
        p = self.Partner.create({"name": "OPR Co", "is_company": True})
        self.assertRegex(p.ref, r"^C\d{5}$")

    def test_person_without_parent_gets_code(self):
        p = self.Partner.create({"name": "OPR Person"})
        self.assertRegex(p.ref, r"^C\d{5}$")

    def test_child_contact_no_code(self):
        parent = self.Partner.create({"name": "OPR Parent", "is_company": True})
        child = self.Partner.create({"name": "OPR Child", "parent_id": parent.id})
        self.assertFalse(child.ref)
        self.assertTrue(parent.ref)

    def test_typed_code_kept(self):
        p = self.Partner.create({"name": "OPR Typed", "is_company": True, "ref": "MINE-1"})
        self.assertEqual(p.ref, "MINE-1")

    def test_copy_new_code(self):
        p = self.Partner.create({"name": "OPR Orig", "is_company": True})
        c = p.copy()
        self.assertTrue(c.ref)
        self.assertNotEqual(c.ref, p.ref)

    def test_name_create_gets_code(self):
        pid, _name = self.Partner.name_create("OPR Quick")
        self.assertRegex(self.Partner.browse(pid).ref, r"^C\d{5}$")

    def test_assign_existing_skips_coded(self):
        coded = self.Partner.create({"name": "OPR Coded", "is_company": True})
        old = coded.ref
        bare = self.Partner.create({"name": "OPR Bare", "is_company": True})
        self.env.cr.execute("UPDATE res_partner SET ref = NULL WHERE id = %s", [bare.id])
        bare.invalidate_recordset(["ref"])
        parent = self.Partner.create({"name": "OPR P2", "is_company": True})
        child = self.Partner.create({"name": "OPR C2", "parent_id": parent.id})
        (coded | bare | child).action_oski_assign_ref()
        self.assertEqual(coded.ref, old)
        self.assertTrue(bare.ref)
        self.assertFalse(child.ref)

    def test_duplicate_filter(self):
        a = self.Partner.create({"name": "OPR Dup A", "is_company": True, "ref": "DUP-1"})
        b = self.Partner.create({"name": "OPR Dup B", "is_company": True, "ref": "DUP-1"})
        c = self.Partner.create({"name": "OPR Uniq", "is_company": True, "ref": "UNIQ-1"})
        found = self.Partner.search([("oski_ref_duplicate", "=", True)])
        self.assertIn(a, found)
        self.assertIn(b, found)
        self.assertNotIn(c, found)
        self.assertTrue(a.oski_ref_duplicate)
        self.assertFalse(c.oski_ref_duplicate)
        self.assertNotIn(a, self.Partner.search([("oski_ref_duplicate", "=", False)]))

    def test_company_specific_sequence(self):
        company_b = self.env["res.company"].create({"name": "OPR Company B"})
        self.env["ir.sequence"].create({
            "name": "Partner Code B", "code": "oski.partner.ref",
            "prefix": "B", "padding": 3, "company_id": company_b.id})
        pb = self.Partner.create({"name": "OPR B Co", "is_company": True, "company_id": company_b.id})
        self.assertRegex(pb.ref, r"^B\d{3}$")
        pa = self.Partner.create({"name": "OPR A Co", "is_company": True})
        self.assertRegex(pa.ref, r"^C\d{5}$")

    def test_user_without_sequence_rights(self):
        user = new_test_user(self.env, login="opr_plain", groups="base.group_user,base.group_partner_manager")
        p = self.Partner.with_user(user).create({"name": "OPR By User", "is_company": True})
        self.assertRegex(p.ref, r"^C\d{5}$")

    def test_company_partner_no_code(self):
        company = self.env["res.company"].create({"name": "OPR Company C"})
        self.assertFalse(company.partner_id.ref)

    def test_user_partner_gets_code(self):
        user = new_test_user(self.env, login="opr_emp", groups="base.group_user")
        self.assertRegex(user.partner_id.ref, r"^C\d{5}$")

    def test_current_company_sequence(self):
        company_b = self.env["res.company"].create({"name": "OPR Company B2"})
        self.env["ir.sequence"].create({
            "name": "Partner Code B2", "code": "oski.partner.ref",
            "prefix": "BB", "padding": 3, "company_id": company_b.id})
        user_b = new_test_user(
            self.env, login="opr_user_b_only", groups="base.group_user,base.group_partner_manager",
            company_id=company_b.id, company_ids=[Command.set(company_b.ids)])
        P = self.Partner.with_user(user_b).with_company(company_b)
        no_company = P.create({"name": "OPR B none", "is_company": True})
        self.assertRegex(no_company.ref, r"^BB\d{3}$")
        in_b = P.create({"name": "OPR B in", "is_company": True, "company_id": company_b.id})
        self.assertRegex(in_b.ref, r"^BB\d{3}$")

    def test_partner_company_a_user_current_b(self):
        company_b = self.env["res.company"].create({"name": "OPR Company B3"})
        self.env["ir.sequence"].create({
            "name": "Partner Code B3", "code": "oski.partner.ref",
            "prefix": "BC", "padding": 3, "company_id": company_b.id})
        company_a = self.env.company
        user = new_test_user(
            self.env, login="opr_user_ab", groups="base.group_user,base.group_partner_manager",
            company_id=company_b.id, company_ids=[Command.set((company_a | company_b).ids)])
        p = self.Partner.with_user(user).with_context(
            allowed_company_ids=[company_b.id, company_a.id]).create(
            {"name": "OPR A partner", "is_company": True, "company_id": company_a.id})
        self.assertRegex(p.ref, r"^C\d{5}$")

    def test_duplicate_filter_other_company_not_counted(self):
        # A twin code in a company the user cannot access is neither counted nor shown.
        company_a = self.env.company
        company_b = self.env["res.company"].create({"name": "OPR Company D"})
        x_a = self.Partner.create(
            {"name": "OPR X A", "is_company": True, "ref": "XCO-1", "company_id": company_a.id})
        self.Partner.create(
            {"name": "OPR X B", "is_company": True, "ref": "XCO-1", "company_id": company_b.id})
        # the superuser sees both companies: XCO-1 is a duplicate there
        self.assertTrue(x_a.oski_ref_duplicate)
        user_a = new_test_user(
            self.env, login="opr_dup_a", groups="base.group_user",
            company_id=company_a.id, company_ids=[Command.set(company_a.ids)])
        P = self.Partner.with_user(user_a)
        self.assertNotIn(x_a, P.search([("oski_ref_duplicate", "=", True)]))
        self.assertFalse(P.browse(x_a.id).oski_ref_duplicate)

    def test_assign_action_for_contact_managers(self):
        action = self.env.ref("oski_partner_ref_sequence.action_oski_assign_partner_ref")
        self.assertIn(self.env.ref("base.group_partner_manager"), action.groups_id)
        plain = new_test_user(self.env, login="opr_act_plain", groups="base.group_user")
        manager = new_test_user(
            self.env, login="opr_act_mgr", groups="base.group_user,base.group_partner_manager")
        Actions = self.env["ir.actions.actions"]

        def bound(user):
            return [a["id"] for a in Actions.with_user(user).get_bindings("res.partner").get("action", ())]
        self.assertNotIn(action.id, bound(plain))
        self.assertIn(action.id, bound(manager))
