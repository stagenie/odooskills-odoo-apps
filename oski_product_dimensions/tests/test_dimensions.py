# -*- coding: utf-8 -*-
from odoo.addons.oski_product_dimensions.hooks import post_init_hook
from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install", "oski_product_dimensions")
class TestOskiProductDimensions(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["res.lang"]._activate_lang("en_US")
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
        cls.env.user.lang = "en_US"
        # The Inventory tab of the product form needs the units-of-measure group.
        cls.env.user.group_ids = [(4, cls.env.ref("uom.group_uom").id)]
        cls.Template = cls.env["product.template"]

    def _set_feet(self, value):
        self.env["ir.config_parameter"].sudo().set_param(
            "product.volume_in_cubic_feet", value)

    def test_volume_from_dimensions(self):
        # Core default: lengths in mm, volume in m3.
        tmpl = self.Template.create({
            "name": "Oski Box", "oski_length": 1000, "oski_width": 500,
            "oski_height": 200})
        self.assertAlmostEqual(tmpl.volume, 0.1, places=6)
        self.assertAlmostEqual(tmpl.product_variant_id.volume, 0.1, places=6)
        self.assertEqual(tmpl.product_variant_id.oski_length, 1000)
        self.assertEqual(tmpl.oski_length_uom_name, "mm")
        # Changing one side recomputes.
        tmpl.oski_height = 400
        self.assertAlmostEqual(tmpl.volume, 0.2, places=6)

    def test_partial_dimensions_keep_typed_volume(self):
        tmpl = self.Template.create({"name": "Oski Partial", "volume": 0.75})
        tmpl.oski_length = 1000
        self.assertEqual(tmpl.volume, 0.75)
        tmpl.oski_width = 1000
        self.assertEqual(tmpl.volume, 0.75)
        tmpl.oski_height = 1000
        self.assertAlmostEqual(tmpl.volume, 1.0, places=6)
        # Cleared again: the last computed volume stays, nothing resets it.
        tmpl.oski_height = 0
        self.assertAlmostEqual(tmpl.volume, 1.0, places=6)
        tmpl.volume = 0.5
        self.assertEqual(tmpl.volume, 0.5)
        tmpl.oski_width = 0
        self.assertEqual(tmpl.volume, 0.5)
        # Onchange as the form does it.
        rec = self.Template.new({"name": "x", "volume": 3.0, "oski_length": 10,
                                 "oski_width": 10})
        rec._onchange_oski_dimensions()
        self.assertEqual(rec.volume, 3.0)

    def test_feet_setting_gives_cubic_feet(self):
        self._set_feet("1")
        tmpl = self.Template.create({
            "name": "Oski Feet", "oski_length": 2, "oski_width": 3,
            "oski_height": 4})
        self.assertEqual(tmpl.oski_length_uom_name, "ft")
        self.assertEqual(tmpl.volume_uom_name, "ft³")
        self.assertAlmostEqual(tmpl.volume, 24.0, places=6)
        rec = self.Template.new({"name": "x", "oski_length": 1, "oski_width": 2,
                                 "oski_height": 5})
        rec._onchange_oski_dimensions()
        self.assertAlmostEqual(rec.volume, 10.0, places=6)

    def test_multi_variant_dimensions_on_variant(self):
        attr = self.env["product.attribute"].create({
            "name": "Oski Size", "value_ids": [
                (0, 0, {"name": "S"}), (0, 0, {"name": "L"})]})
        tmpl = self.Template.create({
            "name": "Oski Multi", "attribute_line_ids": [(0, 0, {
                "attribute_id": attr.id,
                "value_ids": [(6, 0, attr.value_ids.ids)]})]})
        small, large = tmpl.product_variant_ids
        small.write({"oski_length": 1000, "oski_width": 1000,
                     "oski_height": 1000})
        self.assertAlmostEqual(small.volume, 1.0, places=6)
        self.assertEqual(large.volume, 0)

    def test_variant_form_shows_dimensions(self):
        for model, xmlid in (
                ("product.template", "product.product_template_form_view"),
                ("product.product", "product.product_variant_easy_edit_view")):
            view = self.env[model].get_view(self.env.ref(xmlid).id, "form")
            for name in ("oski_length", "oski_width", "oski_height",
                         "oski_length_uom_name"):
                self.assertIn('name="%s"' % name, view["arch"], (model, name))

    def test_small_product_volume_not_rounded_to_zero(self):
        tmpl = self.Template.create({
            "name": "Oski Small", "oski_length": 100, "oski_width": 50,
            "oski_height": 20})
        self.assertEqual(tmpl.volume, 0.0001)
        self.assertEqual(tmpl.product_variant_id.volume, 0.0001)

    def test_precision_hook_never_lowers(self):
        precision = self.env.ref("product.decimal_volume")
        precision.digits = 6
        post_init_hook(self.env)
        self.assertEqual(precision.digits, 6)
        precision.digits = 2
        post_init_hook(self.env)
        self.assertEqual(precision.digits, 4)
