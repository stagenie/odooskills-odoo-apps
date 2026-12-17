# -*- coding: utf-8 -*-
from odoo import fields, models


class ProductCategory(models.Model):
    _inherit = "product.category"

    oski_code_sequence_id = fields.Many2one(
        "ir.sequence",
        string="Reference Sequence",
        ondelete="restrict",
        help="Sequence giving the internal reference of new products of this category. "
             "Empty: the sequence of the parent category, then the general sequence.",
    )

    def _oski_code_sequence(self):
        """Return the sequence of this category, else of its closest parent
        that has one, else an empty recordset (general sequence)."""
        self.ensure_one()
        categ = self.sudo()
        while categ:
            if categ.oski_code_sequence_id:
                return categ.oski_code_sequence_id
            categ = categ.parent_id
        return self.env["ir.sequence"].sudo()
