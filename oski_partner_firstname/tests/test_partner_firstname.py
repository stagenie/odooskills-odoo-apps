# -*- coding: utf-8 -*-
from odoo.tests import Form, TransactionCase, tagged

PARAM = "oski_partner_firstname.order"


@tagged("post_install", "-at_install")
class TestPartnerFirstname(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["res.lang"]._activate_lang("en_US")
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
        cls.Partner = cls.env["res.partner"]
        cls.icp = cls.env["ir.config_parameter"].sudo()
        cls.firm = cls.Partner.create({"name": "Oski Firm", "vat": "OSKI-FAKE-003"})

    def _change_order(self, order, user=None):
        env = self.env(user=user) if user else self.env
        env["res.config.settings"].create({"oski_partner_name_order": order}).execute()
        self.env.invalidate_all()

    def _order(self, order):
        self.icp.set_str(PARAM, order)

    def test_compose_each_order(self):
        P = self.Partner
        self.assertEqual(P._oski_compose_name("John", "Smith", "first_last"), "John Smith")
        self.assertEqual(P._oski_compose_name("John", "Smith", "last_first"), "Smith John")
        self.assertEqual(P._oski_compose_name("John", "Smith", "last_comma_first"), "Smith, John")
        self.assertEqual(P._oski_compose_name("", "Smith", "last_comma_first"), "Smith")
        self.assertEqual(P._oski_compose_name("John", "", "last_first"), "John")
        self._order("last_first")
        p = P.create({"name": "x", "oski_firstname": "Anna", "oski_lastname": "Doe"})
        self.assertEqual(p.name, "Doe Anna")

    def test_split_each_order(self):
        P = self.Partner
        self.assertEqual(P._oski_split_name("Mary Ann Smith", "first_last"), ("Mary Ann", "Smith"))
        self.assertEqual(P._oski_split_name("Smith Mary Ann", "last_first"), ("Mary Ann", "Smith"))
        self.assertEqual(P._oski_split_name("Smith, Mary Ann", "last_comma_first"), ("Mary Ann", "Smith"))
        self.assertEqual(P._oski_split_name("Smith Mary", "last_comma_first"), ("", "Smith Mary"))

    def test_name_only_create_splits(self):
        # a contact of a company is a person: its name is split
        self._order("first_last")
        p = self.Partner.create({"name": "John Smith", "parent_id": self.firm.id})
        self.assertEqual((p.oski_firstname, p.oski_lastname), ("John", "Smith"))
        p.name = "Jane Roe"
        self.assertEqual((p.oski_firstname, p.oski_lastname), ("Jane", "Roe"))
        p.oski_lastname = "Poe"
        self.assertEqual(p.name, "Jane Poe")
        p.oski_firstname = "Janet"
        self.assertEqual(p.name, "Janet Poe")

    def test_company_untouched(self):
        c = self.Partner.create({"name": "Acme Widgets Inc", "vat": "OSKI-FAKE-001"})
        self.assertFalse(c.oski_firstname)
        self.assertFalse(c.oski_lastname)
        c.name = "Acme Gadgets Inc"
        self.assertEqual(c.name, "Acme Gadgets Inc")
        self.assertFalse(c.oski_lastname)

    def test_single_word(self):
        self._order("first_last")
        p = self.Partner.create({"name": "Madonna", "parent_id": self.firm.id})
        self.assertFalse(p.oski_firstname)
        self.assertEqual(p.oski_lastname, "Madonna")
        self.assertEqual(p.name, "Madonna")

    def test_order_change_recomposes(self):
        self._order("first_last")
        p = self.Partner.create({"oski_firstname": "John", "oski_lastname": "Smith"})
        self.assertEqual(p.name, "John Smith")
        c = self.Partner.create({"name": "Big Corp", "vat": "OSKI-FAKE-001"})
        settings = self.env["res.config.settings"].create({"oski_partner_name_order": "last_comma_first"})
        settings.execute()
        p.invalidate_recordset()
        self.assertEqual(p.name, "Smith, John")
        self.assertEqual(c.name, "Big Corp")
        self.assertEqual((p.oski_firstname, p.oski_lastname), ("John", "Smith"))

    def test_user_creation(self):
        self._order("first_last")
        user = self.env["res.users"].create({"name": "Paul Walker", "login": "oski_pw_user"})
        self.assertEqual(user.partner_id.oski_firstname, "Paul")
        self.assertEqual(user.partner_id.oski_lastname, "Walker")
        user.name = "Paula Walker"
        self.assertEqual(user.partner_id.oski_firstname, "Paula")

    def test_post_init_split(self):
        self._order("first_last")
        p = self.Partner.create({"name": "Old Contact Name", "parent_id": self.firm.id})
        user = self.env["res.users"].create({"name": "Old User Name", "login": "oski_old_user"})
        standalone = self.Partner.create({"name": "Old Standalone Name"})
        (p | user.partner_id).with_context(oski_name_sync=True).write(
            {"oski_firstname": False, "oski_lastname": False})
        self.assertFalse(p.oski_lastname)
        from odoo.addons.oski_partner_firstname.hooks import post_init_hook
        post_init_hook(self.env)
        self.assertEqual((p.oski_firstname, p.oski_lastname), ("Old Contact", "Name"))
        self.assertEqual(p.name, "Old Contact Name")
        self.assertEqual((user.partner_id.oski_firstname, user.partner_id.oski_lastname),
                         ("Old User", "Name"))
        # a top-level partner without user is not split: it may be a company
        self.assertFalse(standalone.oski_firstname or standalone.oski_lastname)
        self.assertEqual(standalone.name, "Old Standalone Name")

    def test_name_create(self):
        # quick-created from a many2one (e.g. a quotation customer): it may be a
        # company, so it is neither split nor renamed when the order changes
        self._order("first_last")
        pid, _display = self.Partner.name_create("Acme SARL")
        p = self.Partner.browse(pid)
        self.assertFalse(p.parent_id)
        self.assertFalse(p.oski_firstname or p.oski_lastname)
        self._change_order("last_first")
        self.assertEqual(p.name, "Acme SARL")
        self.assertFalse(p.oski_firstname or p.oski_lastname)
        p.name = "Acme Group SARL"
        self.assertEqual(p.name, "Acme Group SARL")
        self.assertFalse(p.oski_firstname or p.oski_lastname)

    def test_copy(self):
        self._order("first_last")
        p = self.Partner.create({"oski_firstname": "Ada", "oski_lastname": "Lovelace"})
        q = p.copy()
        self.assertEqual(q.oski_lastname, "Lovelace (copy)")
        self.assertEqual(q.name, "Ada Lovelace (copy)")

    def test_form_onchange_composes_name(self):
        self._order("first_last")
        form = Form(self.Partner)
        form.oski_firstname = "Grace"
        form.oski_lastname = "Hopper"
        self.assertEqual(form.name, "Grace Hopper")
        p = form.save()
        self.assertEqual(p.name, "Grace Hopper")

    def test_user_copy(self):
        self._order("first_last")
        user = self.env["res.users"].create({"name": "Paul Walker", "login": "oski_pw_copy"})
        copy = user.copy({"login": "oski_pw_copy2"})
        self.assertEqual(copy.name, "Paul Walker (copy)")
        self.assertEqual(copy.partner_id.oski_lastname, "Walker (copy)")

    def test_copy_explicit_name(self):
        self._order("first_last")
        p = self.Partner.create({"oski_firstname": "Ada", "oski_lastname": "Byron"})
        q = p.copy({"name": "Ada Lovelace"})
        self.assertEqual(q.name, "Ada Lovelace")
        self.assertEqual((q.oski_firstname, q.oski_lastname), ("Ada", "Lovelace"))

    def test_user_copy_explicit_name(self):
        self._order("first_last")
        user = self.env["res.users"].create({"name": "Paul Walker", "login": "oski_pw_c3"})
        copy = user.copy({"name": "Mary Jones", "login": "oski_pw_c4"})
        self.assertEqual(copy.name, "Mary Jones")
        self.assertEqual((copy.partner_id.oski_firstname, copy.partner_id.oski_lastname), ("Mary", "Jones"))

    def test_standalone_person_typed(self):
        # a standalone person is managed once given/family were typed
        self._order("first_last")
        p = self.Partner.create({"name": "Linus Torvalds"})
        self.assertFalse(p.oski_lastname)
        p.write({"oski_firstname": "Linus", "oski_lastname": "Torvalds"})
        self.assertEqual(p.name, "Linus Torvalds")
        p.name = "Linus B. Torvalds"
        self.assertEqual((p.oski_firstname, p.oski_lastname), ("Linus B.", "Torvalds"))

    def test_contact_attached_to_company_is_split(self):
        self._order("first_last")
        p = self.Partner.create({"name": "Marie Curie"})
        self.assertFalse(p.oski_lastname)
        p.parent_id = self.firm
        self.assertEqual((p.oski_firstname, p.oski_lastname), ("Marie", "Curie"))
        child = self.Partner.with_context(default_parent_id=self.firm.id).create(
            {"name": "Pierre Curie"})
        self.assertEqual((child.oski_firstname, child.oski_lastname), ("Pierre", "Curie"))

    def test_company_partner_never_touched(self):
        self._order("first_last")
        company = self.env["res.company"].create({"name": "Jean Dupont"})
        partner = company.partner_id
        self.assertFalse(partner.oski_firstname or partner.oski_lastname)
        # even with the fields of a person, a company's partner is left alone
        # in 20 a company's partner without VAT is not is_company: excluded anyway
        self.assertFalse(partner.is_company)
        partner.with_context(oski_name_sync=True).write({
            "oski_firstname": "Jean", "oski_lastname": "Dupont"})
        partner.name = "Jean Dupont SA"
        self.assertEqual(partner.name, "Jean Dupont SA")
        self.assertEqual(partner.oski_lastname, "Dupont")
        partner.with_context(oski_name_sync=True).write({"name": "Jean Dupont"})
        self._change_order("last_comma_first")
        self.assertEqual(partner.name, "Jean Dupont")
        partner.with_context(oski_name_sync=True).write(
            {"oski_firstname": False, "oski_lastname": False})
        from odoo.addons.oski_partner_firstname.hooks import post_init_hook
        post_init_hook(self.env)
        self.assertFalse(partner.oski_firstname or partner.oski_lastname)
        self.assertEqual(partner.name, "Jean Dupont")

    def test_order_change_skips_renamed_outside(self):
        self._order("first_last")
        kept = self.Partner.create({"name": "John Smith", "parent_id": self.firm.id})
        renamed = self.Partner.create({"name": "Jane Roe", "parent_id": self.firm.id})
        # renamed by another module / an import that bypasses the split
        renamed.with_context(oski_name_sync=True).write({"name": "Dr Jane Roe-Smith"})
        self._change_order("last_first")
        self.assertEqual(kept.name, "Smith John")
        self.assertEqual(renamed.name, "Dr Jane Roe-Smith")
        self._change_order("first_last")
        self.assertEqual(kept.name, "John Smith")
        self.assertEqual(renamed.name, "Dr Jane Roe-Smith")

    def test_order_change_admin_in_one_company(self):
        self._order("first_last")
        other = self.env["res.company"].create({"name": "Oski Other Co"})
        mine = self.env.company
        foreign = self.Partner.create({
            "oski_firstname": "Ann", "oski_lastname": "Lee", "company_id": other.id})
        admin = self.env.ref("base.user_admin")
        admin.write({"company_ids": [(6, 0, [mine.id])], "company_id": mine.id})
        self._change_order("last_first", user=admin)
        self.assertEqual(foreign.name, "Lee Ann")

    def test_vat_and_person_rule_in_20(self):
        # is_company is computed from the VAT in 20; without VAT a top-level
        # partner is still not a person for the module unless the rule says so
        self._order("first_last")
        p = self.Partner.create({"name": "Acme Widgets", "vat": "OSKI-FAKE-002"})
        self.assertTrue(p.is_company)
        self.assertFalse(p.oski_lastname)
        p.vat = False
        self.assertFalse(p.is_company)
        self.assertFalse(p.oski_firstname or p.oski_lastname)
        self.assertEqual(p.name, "Acme Widgets")
        self._change_order("last_first")
        self.assertEqual(p.name, "Acme Widgets")
        p.vat = "OSKI-FAKE-002"
        self.assertTrue(p.is_company)
        self.assertEqual(p.name, "Acme Widgets")
        # a contact of a company is never is_company in 20, even with a VAT
        self._order("first_last")
        contact = self.Partner.create({
            "name": "Rosa Parks", "parent_id": self.firm.id, "vat": "OSKI-FAKE-004"})
        self.assertFalse(contact.is_company)
        self.assertEqual((contact.oski_firstname, contact.oski_lastname), ("Rosa", "Parks"))
