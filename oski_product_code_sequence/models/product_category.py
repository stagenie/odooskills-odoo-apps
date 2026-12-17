# -*- coding: utf-8 -*-
from odoo import fields, models


class ProductCategory(models.Model):
    _inherit = "product.category"

    oski_code_sequence_id = fields.Many2one(
        "ir.sequence",
        string="Reference Sequence",
        ondelete="set null",
        help="Sequence giving the internal reference of new products of this category. "
             "Empty: the sequence of the parent category, then the general sequence.",
    )

    def _oski_code_sequence(self, company=None):
        """Return the sequence of this category, else of its closest parent
        that has one, else an empty recordset (general sequence).

        Categories are shared between companies: a sequence restricted to
        another company than ``company`` is skipped, so a company never draws
        from the numbering of another one."""
        self.ensure_one()
        company = company or self.env.company
        categ = self.sudo()
        while categ:
            sequence = categ.oski_code_sequence_id
            if sequence and (not sequence.company_id or sequence.company_id == company):
                return sequence
            categ = categ.parent_id
        return self.env["ir.sequence"].sudo()
