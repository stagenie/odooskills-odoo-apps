from odoo.exceptions import AccessError, ValidationError
from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install", "oski_crm_lead_product")
class TestOskiCrmLeadProduct(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
        cls.prod_a = cls.env["product.product"].create({
            "name": "Prod A CLP", "type": "consu", "list_price": 100.0})
        cls.prod_b = cls.env["product.product"].create({
            "name": "Prod B CLP", "type": "consu", "list_price": 40.0})
        cls.lead = cls.env["crm.lead"].create({
            "name": "Lead CLP", "type": "opportunity", "expected_revenue": 777.0})
        cls.Line = cls.env["oski.crm.lead.line"]

    def _line(self, product=None, lead=None, **kw):
        vals = {"lead_id": (lead or self.lead).id, "product_id": (product or self.prod_a).id}
        vals.update(kw)
        return self.Line.create(vals)

    def test_line_subtotal_with_discount(self):
        line = self._line(product_uom_qty=3, price_unit=100.0, discount=10.0)
        self.assertAlmostEqual(line.price_subtotal, 270.0)
        self.assertEqual(line.currency_id, self.lead.company_currency)
        line.discount = 0.0
        self.assertAlmostEqual(line.price_subtotal, 300.0)

    def test_defaults_from_product(self):
        line = self._line()
        self.assertEqual(line.product_uom_id, self.prod_a.uom_id)
        self.assertAlmostEqual(line.price_unit, 100.0)
        self.assertAlmostEqual(line.product_uom_qty, 1.0)
        self.assertTrue(line.name)

    def test_expected_revenue_follows_lines(self):
        self.assertAlmostEqual(self.lead.expected_revenue, 777.0)
        l1 = self._line(product_uom_qty=2, price_unit=50.0)
        self.assertAlmostEqual(self.lead.expected_revenue, 100.0)
        l2 = self._line(self.prod_b, product_uom_qty=1, discount=50.0)
        self.assertAlmostEqual(self.lead.expected_revenue, 120.0)
        l1.product_uom_qty = 4
        self.assertAlmostEqual(self.lead.expected_revenue, 220.0)
        l2.unlink()
        self.assertAlmostEqual(self.lead.expected_revenue, 200.0)
        self.assertEqual(self.lead.oski_line_count, 1)

    def test_last_line_removed_keeps_manual_revenue(self):
        line = self._line(price_unit=60.0)
        self.assertAlmostEqual(self.lead.expected_revenue, 60.0)
        line.unlink()
        self.assertAlmostEqual(self.lead.expected_revenue, 60.0)
        self.assertEqual(self.lead.oski_line_count, 0)
        self.lead.expected_revenue = 900.0
        self.assertAlmostEqual(self.lead.expected_revenue, 900.0)
        self.lead.invalidate_recordset()
        self.assertAlmostEqual(self.lead.expected_revenue, 900.0)

    def test_lines_created_with_lead(self):
        lead = self.env["crm.lead"].create({
            "name": "Lead CLP 2", "type": "opportunity",
            "oski_line_ids": [(0, 0, {"product_id": self.prod_a.id, "product_uom_qty": 2})],
        })
        self.assertAlmostEqual(lead.expected_revenue, 200.0)

    def test_merge_keeps_all_product_lines(self):
        lead_b = self.env["crm.lead"].create({
            "name": "Lead CLP merge", "type": "opportunity", "expected_revenue": 5.0})
        self._line(price_unit=100.0)
        self._line(self.prod_b, lead=lead_b, price_unit=40.0)
        kept = (self.lead | lead_b)._merge_opportunity(auto_unlink=True)
        self.assertFalse(((self.lead | lead_b) - kept).exists())
        self.assertEqual(len(kept.oski_line_ids), 2)
        self.assertEqual(kept.oski_line_ids.mapped("product_id"), self.prod_a | self.prod_b)
        self.assertAlmostEqual(kept.expected_revenue, 140.0)

    def test_uom_category_check(self):
        uom_dozen = self.env["uom.uom"].create({
            "name": "Box CLP", "relative_factor": 12.0, "relative_uom_id": self.prod_a.uom_id.id})
        uom_kg = self.env.ref("uom.product_uom_kgm")
        line = self._line()
        with self.assertRaises(ValidationError):
            line.product_uom_id = uom_kg
        with self.assertRaises(ValidationError):
            line.product_uom_id = uom_dozen
        self.prod_a.uom_ids = [(4, uom_dozen.id)]
        line.product_uom_id = uom_dozen
        self.assertEqual(line.product_uom_id, uom_dozen)

    def test_salesman_own_leads_only(self):
        group = self.env.ref("sales_team.group_sale_salesman")
        u1 = self.env["res.users"].create({
            "name": "Sales 1 CLP", "login": "sales1_clp", "group_ids": [(6, 0, [group.id, self.env.ref("base.group_user").id])]})
        u2 = self.env["res.users"].create({
            "name": "Sales 2 CLP", "login": "sales2_clp", "group_ids": [(6, 0, [group.id, self.env.ref("base.group_user").id])]})
        lead1 = self.env["crm.lead"].create({"name": "L1 CLP", "user_id": u1.id})
        lead2 = self.env["crm.lead"].create({"name": "L2 CLP", "user_id": u2.id})
        l1 = self._line(lead=lead1, price_unit=10.0)
        l2 = self._line(lead=lead2, price_unit=20.0)
        Line1 = self.Line.with_user(u1)
        self.assertEqual(Line1.search([("id", "in", (l1 | l2).ids)]), l1)
        # the salesman fills their own lead through the lead form values
        lead1_u1 = lead1.with_user(u1)
        lead1_u1.write({"oski_line_ids": [(0, 0, {"product_id": self.prod_b.id, "product_uom_qty": 2})]})
        self.assertAlmostEqual(lead1.expected_revenue, 90.0)
        l1.with_user(u1).write({"discount": 10.0})
        l1.with_user(u1).unlink()
        with self.assertRaises(AccessError):
            l2.with_user(u1).write({"discount": 10.0})
        with self.assertRaises(AccessError):
            Line1.create({"lead_id": lead2.id, "product_id": self.prod_a.id})

    def test_lead_form_opens_for_plain_user(self):
        group = self.env["res.groups"].create({"name": "CLP crm reader"})
        self.env["ir.model.access"].create({
            "name": "clp crm read", "model_id": self.env.ref("crm.model_crm_lead").id,
            "group_id": group.id, "perm_read": True})
        user = self.env["res.users"].create({
            "name": "Plain CLP", "login": "plain_clp",
            "group_ids": [(6, 0, [self.env.ref("base.group_user").id, group.id])]})
        lead = self.lead.with_user(user)
        self._line()
        views = lead.get_views([(False, "form"), (False, "list")])
        self.assertIn("form", views["views"])
        self.assertTrue(lead.read(["name", "expected_revenue"]))
        with self.assertRaises(AccessError):
            self.Line.with_user(user).search([])
