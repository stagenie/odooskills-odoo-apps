# -*- coding: utf-8 -*-
from odoo import api, models

from .res_partner import SYNC_KEY


class ResUsers(models.Model):
    _inherit = "res.users"

    @api.model_create_multi
    def create(self, vals_list):
        users = super().create(vals_list)
        # the partner of a user is a person: split the name it was created with
        Partner = self.env["res.partner"]
        company_partner_ids = Partner._oski_company_partner_ids()
        partners = users.partner_id.filtered(
            lambda p: p.name and not p.is_company and p.id not in company_partner_ids
            and not (p.oski_firstname or p.oski_lastname))
        order = Partner._oski_get_order()
        for partner in partners:
            first, last = Partner._oski_split_name(partner.name, order)
            partner.with_context(**{SYNC_KEY: True}).write(
                {"oski_firstname": first, "oski_lastname": last})
        return users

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
