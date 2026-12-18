# -*- coding: utf-8 -*-
from odoo import fields, models

from .res_partner import DEFAULT_ORDER, PARAM


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    oski_partner_name_order = fields.Selection(
        [("first_last", "First Last (John Smith)"),
         ("last_first", "Last First (Smith John)"),
         ("last_comma_first", "Last, First (Smith, John)")],
        string="Contact Name Order",
        default=DEFAULT_ORDER,
        config_parameter=PARAM,
        help="Order used to build the name of an individual contact from its "
             "given and family names, and to split a name typed in one piece.",
    )

    def set_values(self):
        previous = self.env["ir.config_parameter"].sudo().get_param(PARAM, DEFAULT_ORDER)
        res = super().set_values()
        if self.oski_partner_name_order and self.oski_partner_name_order != previous:
            # superuser inside: the partners of every company, whatever the
            # companies of the administrator
            self.env["res.partner"]._oski_recompose_all(previous or DEFAULT_ORDER)
        return res
