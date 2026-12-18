# -*- coding: utf-8 -*-
from odoo import models


class ResUsers(models.Model):
    _inherit = "res.users"

    def copy_data(self, default=None):
        vals_list = super().copy_data(default=default)
        for user, vals in zip(self, vals_list):
            partner = user.partner_id
            if not partner.is_company and partner.oski_lastname and "oski_lastname" in vals \
                    and not (default and "name" in default):
                # the "(copy)" suffix of the name must survive the compose on create
                vals["oski_lastname"] = self.env._("%s (copy)", partner.oski_lastname)
        return vals_list
