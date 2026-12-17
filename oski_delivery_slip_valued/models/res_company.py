# -*- coding: utf-8 -*-
from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    oski_delivery_valued_default = fields.Boolean(
        string="Valued Delivery Slips",
        default=False,
        help="Print prices and totals on delivery slips unless the customer says otherwise.",
    )
