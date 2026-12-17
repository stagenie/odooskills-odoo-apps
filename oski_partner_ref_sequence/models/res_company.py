# -*- coding: utf-8 -*-
from odoo import api, models


class ResCompany(models.Model):
    _inherit = "res.company"

    @api.model_create_multi
    def create(self, vals_list):
        # the partner of a company is not a counterparty: no partner code
        return super(ResCompany, self.with_context(_oski_no_partner_ref=True)).create(vals_list)
