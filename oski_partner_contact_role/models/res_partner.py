# -*- coding: utf-8 -*-
from odoo import fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    oski_role_ids = fields.Many2many(
        "oski.partner.role",
        "oski_partner_role_res_partner_rel",
        "partner_id",
        "role_id",
        string="Contact roles",
        context={"active_test": False},
        help="Roles this contact plays for the company, such as decision maker or billing.",
    )
