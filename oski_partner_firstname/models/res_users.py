# -*- coding: utf-8 -*-
from odoo import models


class ResUsers(models.Model):
    _inherit = "res.users"

    def copy_data(self, default=None):
        vals_list = super().copy_data(default=default)
        default = default or {}
        explicit_oski = "oski_firstname" in default or "oski_lastname" in default
        for user, vals in zip(self, vals_list):
            partner = user.partner_id
            if partner.is_company or explicit_oski or "oski_lastname" not in vals:
                continue
            if "name" in default:
                vals.pop("oski_firstname", None)
                vals.pop("oski_lastname", None)
            elif "partner_id" not in default and partner.oski_lastname:
                # the "(copy)" suffix of the name must survive the compose on create
                vals["oski_lastname"] = self.env._("%s (copy)", partner.oski_lastname)
        return vals_list
