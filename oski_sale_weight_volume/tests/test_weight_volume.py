# -*- coding: utf-8 -*-
from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestOskiSaleWeightVolume(TransactionCase):
    """Poids et volume totaux d'un devis."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["res.lang"]._activate_lang("en_US")
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
        cls.partner = cls.env["res.partner"].create({"name": "Client WV", "lang": "en_US"})
        Product = cls.env["product.product"]
        cls.goods = Product.create({"name": "Goods WV", "type": "consu", "weight": 2.0, "volume": 0.5})
        cls.goods2 = Product.create({"name": "Goods2 WV", "type": "consu", "weight": 1.0, "volume": 0.25})
        cls.service = Product.create({"name": "Service WV", "type": "service", "weight": 9.0, "volume": 9.0})
        cls.combo_item_product = Product.create({"name": "Combo item WV", "type": "consu", "weight": 3.0, "volume": 1.0})
        cls.dozen = cls.env.ref("uom.product_uom_dozen")
        cls.unit = cls.env.ref("uom.product_uom_unit")

    def _order(self, lines):
        return self.env["sale.order"].create({
            "partner_id": self.partner.id,
            "order_line": [(0, 0, vals) for vals in lines],
        })

    def _set_params(self, **params):
        for key, value in params.items():
            self.env["ir.config_parameter"].sudo().set_param(key, value)

    def test_totals_physical_goods_only(self):
        combo = self.env["product.product"].create({
            "name": "Combo WV", "type": "combo", "weight": 50.0, "volume": 50.0,
            "combo_ids": [(0, 0, {
                "name": "Combo WV choice",
                "combo_item_ids": [(0, 0, {"product_id": self.combo_item_product.id})],
            })],
        })
        order = self._order([
            {"display_type": "line_section", "name": "Section"},
            {"product_id": self.goods.id, "product_uom_qty": 3},
            {"product_id": self.service.id, "product_uom_qty": 5},
            {"display_type": "line_note", "name": "Note"},
            {"product_id": self.goods2.id, "product_uom_qty": 4},
            {"product_id": combo.id, "product_uom_qty": 1},
        ])
        combo_line = order.order_line.filtered(lambda l: l.product_id == combo)
        order.write({"order_line": [(0, 0, {
            "product_id": self.combo_item_product.id,
            "product_uom_qty": 2,
            "linked_line_id": combo_line.id,
            "combo_item_id": combo.combo_ids.combo_item_ids.id,
        })]})
        # 3*2 + 4*1 + 2*3 = 16 ; volumes 3*0.5 + 4*0.25 + 2*1 = 4.5
        self.assertAlmostEqual(order.oski_total_weight, 16.0)
        self.assertAlmostEqual(order.oski_total_volume, 4.5)

    def test_uom_conversion_dozen(self):
        order = self._order([
            {"product_id": self.goods.id, "product_uom_qty": 2, "product_uom_id": self.dozen.id},
        ])
        self.assertAlmostEqual(order.oski_total_weight, 2 * 12 * 2.0)
        self.assertAlmostEqual(order.oski_total_volume, 2 * 12 * 0.5)

    def test_totals_follow_line_changes(self):
        order = self._order([{"product_id": self.goods.id, "product_uom_qty": 1}])
        self.assertAlmostEqual(order.oski_total_weight, 2.0)
        order.order_line.product_uom_qty = 5
        self.assertAlmostEqual(order.oski_total_weight, 10.0)

    def test_units_follow_settings(self):
        order = self._order([{"product_id": self.goods.id, "product_uom_qty": 1}])
        self.assertEqual(order.oski_weight_uom_name, "kg")
        self.assertEqual(order.oski_volume_uom_name, "m³")
        self._set_params(**{"product.weight_in_lbs": "1", "product.volume_in_cubic_feet": "1"})
        order.invalidate_recordset()
        self.assertEqual(order.oski_weight_uom_name, "lb")
        self.assertEqual(order.oski_volume_uom_name, "ft³")

    def _render(self, order):
        html = self.env["ir.actions.report"]._render_qweb_html(
            "sale.action_report_saleorder", order.ids)[0]
        return html.decode()

    def test_report_prints_totals(self):
        order = self._order([{"product_id": self.goods.id, "product_uom_qty": 3}])
        html = self._render(order)
        self.assertIn("oski_total_weight_volume", html)
        self.assertIn("Total Weight", html)
        self.assertIn("Total Volume", html)
        self.assertIn("6.00", html)

    def test_report_hides_zero_totals(self):
        order = self._order([{"product_id": self.service.id, "product_uom_qty": 3}])
        self.assertEqual(order.oski_total_weight, 0.0)
        html = self._render(order)
        self.assertNotIn("oski_total_weight_volume", html)

    def test_form_hides_zero_totals(self):
        # same rule as the PDF: a services-only order shows no weight block
        arch = self.env["sale.order"].get_views([(False, "form")])["views"]["form"]["arch"]
        self.assertIn(
            'invisible="not oski_total_weight and not oski_total_volume"', arch)
