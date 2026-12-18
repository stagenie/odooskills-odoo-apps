# -*- coding: utf-8 -*-
from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestOskiPurchaseWeightVolume(TransactionCase):
    """Total weight and volume of a request for quotation / purchase order."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["res.lang"]._activate_lang("en_US")
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
        cls.partner = cls.env["res.partner"].create({"name": "Vendor WV", "lang": "en_US"})
        Product = cls.env["product.product"]
        cls.goods = Product.create({"name": "Goods PWV", "type": "consu", "weight": 2.0, "volume": 0.5})
        cls.goods2 = Product.create({"name": "Goods2 PWV", "type": "consu", "weight": 1.0, "volume": 0.25})
        cls.service = Product.create({"name": "Service PWV", "type": "service", "weight": 9.0, "volume": 9.0})
        cls.dozen = cls.env.ref("uom.product_uom_dozen")

    def _order(self, lines):
        return self.env["purchase.order"].create({
            "partner_id": self.partner.id,
            "order_line": [(0, 0, vals) for vals in lines],
        })

    def _line(self, product, qty, uom=None):
        vals = {"product_id": product.id, "product_qty": qty, "price_unit": 1.0}
        if uom:
            vals["product_uom_id"] = uom.id
        return vals

    def test_totals_physical_goods_only(self):
        order = self._order([
            {"display_type": "line_section", "name": "Section", "product_qty": 0},
            self._line(self.goods, 3),
            self._line(self.service, 5),
            {"display_type": "line_note", "name": "Note", "product_qty": 0},
            self._line(self.goods2, 4),
        ])
        # 3*2 + 4*1 = 10 ; volumes 3*0.5 + 4*0.25 = 2.5
        self.assertAlmostEqual(order.oski_total_weight, 10.0)
        self.assertAlmostEqual(order.oski_total_volume, 2.5)

    def test_uom_conversion_dozen(self):
        order = self._order([self._line(self.goods, 2, self.dozen)])
        self.assertAlmostEqual(order.oski_total_weight, 2 * 12 * 2.0)
        self.assertAlmostEqual(order.oski_total_volume, 2 * 12 * 0.5)

    def test_totals_follow_line_changes(self):
        order = self._order([self._line(self.goods, 1)])
        self.assertAlmostEqual(order.oski_total_weight, 2.0)
        order.order_line.product_qty = 5
        self.assertAlmostEqual(order.oski_total_weight, 10.0)

    def test_units_follow_settings(self):
        order = self._order([self._line(self.goods, 1)])
        self.assertEqual(order.oski_weight_uom_name, "kg")
        self.assertEqual(order.oski_volume_uom_name, "m³")
        params = self.env["ir.config_parameter"].sudo()
        params.set_param("product.weight_in_lbs", "1")
        params.set_param("product.volume_in_cubic_feet", "1")
        order.invalidate_recordset()
        self.assertEqual(order.oski_weight_uom_name, "lb")
        self.assertEqual(order.oski_volume_uom_name, "ft³")

    def _render(self, xmlid, order):
        return self.env["ir.actions.report"]._render_qweb_html(xmlid, order.ids)[0].decode()

    def test_report_prints_totals(self):
        order = self._order([self._line(self.goods, 3)])
        for name in ("purchase.report_purchaseorder", "purchase.report_purchasequotation"):
            html = self._render(name, order)
            self.assertIn("oski_total_weight_volume", html, name)
            self.assertIn("Total Weight", html)
            self.assertIn("Total Volume", html)
            self.assertIn("6.00", html)

    def test_report_hides_zero_totals(self):
        order = self._order([self._line(self.service, 3)])
        self.assertEqual(order.oski_total_weight, 0.0)
        for name in ("purchase.report_purchaseorder", "purchase.report_purchasequotation"):
            self.assertNotIn("oski_total_weight_volume", self._render(name, order), name)

    def test_form_block_hidden_at_zero(self):
        arch = self.env["purchase.order"].get_views([(False, "form")])["views"]["form"]["arch"]
        self.assertIn('invisible="not oski_total_weight and not oski_total_volume"', arch)
