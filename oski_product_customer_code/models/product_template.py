# -*- coding: utf-8 -*-
from odoo import fields, models


class ProductTemplate(models.Model):
    _inherit = "product.template"

    oski_customer_code_ids = fields.One2many(
        "oski.product.customer.code", "product_tmpl_id", string="Customer Codes")
