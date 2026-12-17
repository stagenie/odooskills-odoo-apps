# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class ResCompany(models.Model):
    _inherit = "res.company"

    oski_sale_period_months = fields.Integer(
        string="ABC Period (months)", default=12,
        help="ABC classes use the confirmed orders of the last N months.")
    oski_sale_abc_a = fields.Float(
        string="Class A Threshold (%)", default=80.0,
        help="Items whose cumulative share of sales is at most this value are class A.")
    oski_sale_abc_b = fields.Float(
        string="Class B Threshold (%)", default=95.0,
        help="Items whose cumulative share of sales is at most this value (and above A) are class B.")
    oski_sale_dormant_factor = fields.Float(
        string="Dormant Factor", default=2.0,
        help="A customer is dormant when the days since the last order exceed "
             "this factor times the average interval between orders.")

    @api.constrains("oski_sale_period_months", "oski_sale_abc_a",
                    "oski_sale_abc_b", "oski_sale_dormant_factor")
    def _check_oski_sale_analysis_params(self):
        for company in self:
            if company.oski_sale_period_months < 1:
                raise ValidationError(_("The ABC period must be at least one month."))
            if not 0 < company.oski_sale_abc_a < company.oski_sale_abc_b <= 100:
                raise ValidationError(_(
                    "ABC thresholds must satisfy 0 < A < B <= 100."))
            if company.oski_sale_dormant_factor <= 0:
                raise ValidationError(_("The dormant factor must be positive."))
