# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class ResCompany(models.Model):
    _inherit = "res.company"

    oski_purchase_period_months = fields.Integer(
        string="Purchase Analysis Period (months)", default=12,
        help="ABC classes, price variance and vendor dependency use the purchase "
             "orders confirmed in the last N months.")
    oski_purchase_abc_a = fields.Float(
        string="Purchase Class A Threshold (%)", default=80.0,
        help="Items whose cumulative share of purchases is at most this value are class A.")
    oski_purchase_abc_b = fields.Float(
        string="Purchase Class B Threshold (%)", default=95.0,
        help="Items whose cumulative share of purchases is at most this value "
             "(and above A) are class B.")

    @api.constrains("oski_purchase_period_months", "oski_purchase_abc_a", "oski_purchase_abc_b")
    def _check_oski_purchase_analysis_params(self):
        for company in self:
            if company.oski_purchase_period_months < 1:
                raise ValidationError(_("The purchase analysis period must be at least one month."))
            if not 0 < company.oski_purchase_abc_a < company.oski_purchase_abc_b <= 100:
                raise ValidationError(_(
                    "Purchase ABC thresholds must satisfy 0 < A < B <= 100."))
