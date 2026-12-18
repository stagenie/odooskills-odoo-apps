from odoo.tests import Form
from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install", "oski_crm_lead_product_sale")
class TestOskiCrmLeadProductSale(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
        cls.prod_a = cls.env["product.product"].create({
            "name": "Prod A CLPS", "type": "consu", "list_price": 100.0})
        cls.prod_b = cls.env["product.product"].create({
            "name": "Prod B CLPS", "type": "consu", "list_price": 40.0})
        # discounts on quotation lines are visible only with this sales option
        cls.env.user.group_ids = [(4, cls.env.ref("sale.group_discount_per_so_line").id)]
        cls.partner = cls.env["res.partner"].create({"name": "Partner CLPS"})
        cls.lead = cls.env["crm.lead"].create({
            "name": "Lead CLPS", "type": "opportunity", "partner_id": cls.partner.id})

    def _new_quotation(self, lead):
        action = lead.action_sale_quotations_new()
        ctx = dict(action["context"])
        with Form(self.env["sale.order"].with_context(**ctx)) as form:
            pass
        return form.record

    def test_new_quotation_gets_lead_lines(self):
        self.env["oski.crm.lead.line"].create([
            {"lead_id": self.lead.id, "product_id": self.prod_a.id,
             "product_uom_qty": 3, "price_unit": 90.0, "discount": 10.0},
            {"lead_id": self.lead.id, "product_id": self.prod_b.id, "product_uom_qty": 2},
        ])
        order = self._new_quotation(self.lead)
        self.assertEqual(order.opportunity_id, self.lead)
        lines = order.order_line.sorted("sequence")
        self.assertEqual(lines.mapped("product_id"), self.prod_a | self.prod_b)
        la = lines.filtered(lambda l: l.product_id == self.prod_a)
        lb = lines.filtered(lambda l: l.product_id == self.prod_b)
        self.assertEqual(la.product_uom_qty, 3)
        self.assertAlmostEqual(la.price_unit, 90.0)
        self.assertAlmostEqual(la.discount, 10.0)
        # Odoo 20 shows `label` on documents: the product name appears once, not twice.
        self.assertEqual(la.label.count(self.prod_a.name), 1)
        self.assertEqual(lb.product_uom_qty, 2)
        self.assertAlmostEqual(lb.price_unit, 40.0)
        self.assertAlmostEqual(lb.discount, 0.0)

    def test_no_lines_core_behaviour(self):
        ctx = self.lead._prepare_opportunity_quotation_context()
        self.assertNotIn("default_order_line", ctx)
        order = self._new_quotation(self.lead)
        self.assertFalse(order.order_line)
        self.assertEqual(order.partner_id, self.partner)


@tagged("post_install", "-at_install", "oski_crm_lead_product_sale")
class TestOskiCrmLeadProductSalePricelist(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
        user_group = cls.env.ref("base.group_user")
        user_group.write({"implied_ids": [
            (4, cls.env.ref("product.group_product_pricelist").id),
            (4, cls.env.ref("sale.group_discount_per_so_line").id)]})
        cls.prod = cls.env["product.product"].create({
            "name": "Prod PL CLPS", "type": "consu", "list_price": 100.0})
        cls.company = cls.env.company
        eur, usd = cls.env.ref("base.EUR"), cls.env.ref("base.USD")
        cls.other = eur if cls.company.currency_id != eur else usd
        cls.other.active = True
        cls.env["res.currency.rate"].search([
            ("currency_id", "in", (cls.other | cls.company.currency_id).ids)]).unlink()
        cls.env["res.currency.rate"].create({
            "currency_id": cls.other.id, "rate": 0.5, "name": "2020-01-01",
            "company_id": cls.company.id})
        cls.pl_other = cls.env["product.pricelist"].create({
            "name": "PL other CLPS", "currency_id": cls.other.id})
        cls.pl_plain = cls.env["product.pricelist"].create({
            "name": "PL plain CLPS", "currency_id": cls.company.currency_id.id})
        cls.pl_fixed = cls.env["product.pricelist"].create({
            "name": "PL fixed 70 CLPS", "currency_id": cls.company.currency_id.id,
            "item_ids": [(0, 0, {"compute_price": "fixed", "fixed_price": 70.0,
                                 "applied_on": "3_global"})]})

    def _lead(self, pricelist):
        partner = self.env["res.partner"].create({
            "name": "Partner PL CLPS", "property_product_pricelist": pricelist.id})
        lead = self.env["crm.lead"].create({
            "name": "Lead PL CLPS", "type": "opportunity", "partner_id": partner.id})
        self.env["oski.crm.lead.line"].create({
            "lead_id": lead.id, "product_id": self.prod.id, "product_uom_qty": 2,
            "price_unit": 90.0, "discount": 10.0})
        return lead

    def _form(self, lead):
        return Form(self.env["sale.order"].with_context(**dict(lead.action_sale_quotations_new()["context"])))

    def test_price_converted_to_quotation_currency(self):
        lead = self._lead(self.pl_other)
        self.assertEqual(lead.oski_line_ids.currency_id, self.company.currency_id)
        with self._form(lead) as form:
            pass
        order = form.record
        self.assertEqual(order.currency_id, self.other)
        self.assertAlmostEqual(order.order_line.price_unit, 45.0)
        self.assertAlmostEqual(order.order_line.discount, 10.0)

    def test_same_currency_price_unchanged(self):
        lead = self._lead(self.pl_plain)
        with self._form(lead) as form:
            pass
        self.assertAlmostEqual(form.record.order_line.price_unit, 90.0)
        self.assertAlmostEqual(form.record.order_line.discount, 10.0)

    def test_new_quotation_keeps_lead_prices(self):
        lead = self._lead(self.pl_fixed)
        with self._form(lead) as form:
            pass
        self.assertAlmostEqual(form.record.order_line.price_unit, 90.0)
        self.assertAlmostEqual(form.record.order_line.discount, 10.0)

    def test_new_quotation_user_pricelist_reprices(self):
        lead = self._lead(self.pl_plain)
        form = self._form(lead)
        form.pricelist_id = self.pl_fixed
        order = form.save()
        self.assertAlmostEqual(order.order_line.price_unit, 70.0)

    def test_existing_quotation_from_lead_reprices(self):
        lead = self._lead(self.pl_plain)
        with self._form(lead) as form:
            pass
        order = form.record
        self.assertAlmostEqual(order.order_line.price_unit, 90.0)
        self.assertNotIn("oski_keep_lead_prices", lead.action_view_sale_quotation()["context"])
        # even with the full lead context (flag included), a saved order reprices
        ctx = lead._prepare_opportunity_quotation_context()
        self.assertTrue(ctx.get("oski_keep_lead_prices"))
        with Form(order.with_context(**ctx)) as form2:
            form2.pricelist_id = self.pl_fixed
        self.assertAlmostEqual(order.order_line.price_unit, 70.0)
