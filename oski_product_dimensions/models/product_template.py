# -*- coding: utf-8 -*-
from odoo import api, fields, models

DIMENSION_FIELDS = ("oski_length", "oski_width", "oski_height")


class ProductTemplate(models.Model):
    _inherit = "product.template"

    # Same pattern as the core `volume` / `weight`: the template field mirrors
    # the field of the single variant, and writes go down to it.
    oski_length = fields.Float(
        "Product Length", digits=(16, 3), compute="_compute_oski_length",
        inverse="_set_oski_length", store=True)
    oski_width = fields.Float(
        "Product Width", digits=(16, 3), compute="_compute_oski_width",
        inverse="_set_oski_width", store=True)
    oski_height = fields.Float(
        "Product Height", digits=(16, 3), compute="_compute_oski_height",
        inverse="_set_oski_height", store=True)
    oski_length_uom_name = fields.Char(
        "Dimension Unit Label", compute="_compute_oski_length_uom_name")

    def _get_related_fields_variant_template(self):
        # Core copies these template values onto the first variant on create.
        return super()._get_related_fields_variant_template() + list(DIMENSION_FIELDS)

    @api.depends("product_variant_ids.oski_length")
    def _compute_oski_length(self):
        self._compute_template_field_from_variant_field("oski_length")

    def _set_oski_length(self):
        self._set_product_variant_field("oski_length")

    @api.depends("product_variant_ids.oski_width")
    def _compute_oski_width(self):
        self._compute_template_field_from_variant_field("oski_width")

    def _set_oski_width(self):
        self._set_product_variant_field("oski_width")

    @api.depends("product_variant_ids.oski_height")
    def _compute_oski_height(self):
        self._compute_template_field_from_variant_field("oski_height")

    def _set_oski_height(self):
        self._set_product_variant_field("oski_height")

    @api.depends("type")
    def _compute_oski_length_uom_name(self):
        self.oski_length_uom_name = \
            self._get_length_uom_name_from_ir_config_parameter()

    @api.model
    def _oski_volume_from_dimensions(self, length, width, height):
        """Volume in the unit of the settings, or None while a side is missing.

        Settings give lengths in mm and volumes in m3 (default), or lengths in
        ft and volumes in ft3 (the same switch).
        """
        if not (length > 0 and width > 0 and height > 0):
            return None
        volume = length * width * height
        if self._get_length_uom_id_from_ir_config_parameter() \
                != self.env.ref("uom.product_uom_foot"):
            volume *= 1e-9  # mm3 -> m3
        return volume

    @api.onchange(*DIMENSION_FIELDS)
    def _onchange_oski_dimensions(self):
        for rec in self:
            volume = rec._oski_volume_from_dimensions(
                rec.oski_length, rec.oski_width, rec.oski_height)
            if volume is not None:
                rec.volume = volume
