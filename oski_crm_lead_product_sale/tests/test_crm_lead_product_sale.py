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
