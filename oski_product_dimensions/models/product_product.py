# -*- coding: utf-8 -*-
from odoo import api, fields, models

from .product_template import DIMENSION_FIELDS


class ProductProduct(models.Model):
    _inherit = "product.product"

    oski_length = fields.Float("Product Length", digits=(16, 3))
    oski_width = fields.Float("Product Width", digits=(16, 3))
    oski_height = fields.Float("Product Height", digits=(16, 3))

    def _oski_apply_volume(self):
        for rec in self:
            volume = rec.product_tmpl_id._oski_volume_from_dimensions(
                rec.oski_length, rec.oski_width, rec.oski_height)
            if volume is not None and volume != rec.volume:
                rec.volume = volume

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        for rec, vals in zip(records, vals_list):
            if any(f in vals for f in DIMENSION_FIELDS):
                rec._oski_apply_volume()
        return records

    def write(self, vals):
        res = super().write(vals)
        if any(f in vals for f in DIMENSION_FIELDS):
            self._oski_apply_volume()
        return res

    @api.onchange(*DIMENSION_FIELDS)
    def _onchange_oski_dimensions(self):
        for rec in self:
            volume = rec.product_tmpl_id._oski_volume_from_dimensions(
                rec.oski_length, rec.oski_width, rec.oski_height)
            if volume is not None:
                rec.volume = volume
