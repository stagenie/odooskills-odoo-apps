# -*- coding: utf-8 -*-
from odoo import fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    oski_delivery_valued = fields.Selection(
        [("default", "Company default"), ("yes", "Valued"), ("no", "Not valued")],
        string="Delivery Slip Prices",
        default="default",
        help="Whether delivery slips for this customer show prices. "
             "Read on the commercial partner (the company, not the contact).",
    )
