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
        self._order("first_last")
        p = self.Partner.create({"name": "John Smith"})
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
        p = self.Partner.create({"name": "Madonna"})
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
        p = self.Partner.create({"name": "Old Contact Name"})
        p.with_context(oski_name_sync=True).write({"oski_firstname": False, "oski_lastname": False})
        self.assertFalse(p.oski_lastname)
        from odoo.addons.oski_partner_firstname.hooks import post_init_hook
        post_init_hook(self.env)
        self.assertEqual((p.oski_firstname, p.oski_lastname), ("Old Contact", "Name"))
        self.assertEqual(p.name, "Old Contact Name")

    def test_name_create(self):
        self._order("first_last")
        pid, _display = self.Partner.name_create("Carl Gauss")
        p = self.Partner.browse(pid)
        self.assertEqual((p.oski_firstname, p.oski_lastname), ("Carl", "Gauss"))

    def test_copy(self):
        self._order("first_last")
        p = self.Partner.create({"name": "Ada Lovelace"})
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
        p = self.Partner.create({"name": "Ada Byron"})
        q = p.copy({"name": "Ada Lovelace"})
        self.assertEqual(q.name, "Ada Lovelace")
        self.assertEqual((q.oski_firstname, q.oski_lastname), ("Ada", "Lovelace"))

    def test_user_copy_explicit_name(self):
        self._order("first_last")
        user = self.env["res.users"].create({"name": "Paul Walker", "login": "oski_pw_c3"})
        copy = user.copy({"name": "Mary Jones", "login": "oski_pw_c4"})
        self.assertEqual(copy.name, "Mary Jones")
        self.assertEqual((copy.partner_id.oski_firstname, copy.partner_id.oski_lastname), ("Mary", "Jones"))

    def test_vat_makes_company_in_20(self):
        # is_company is computed from the VAT in 20: a value in vals is ignored
        self._order("first_last")
        p = self.Partner.create({"name": "Acme Widgets", "vat": "OSKI-FAKE-002"})
        self.assertTrue(p.is_company)
        self.assertFalse(p.oski_lastname)
        p.vat = False
        self.assertFalse(p.is_company)
        self.assertEqual((p.oski_firstname, p.oski_lastname), ("Acme", "Widgets"))
        p.vat = "OSKI-FAKE-002"
        self.assertTrue(p.is_company)
        self.assertEqual(p.name, "Acme Widgets")
