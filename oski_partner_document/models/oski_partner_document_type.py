# -*- coding: utf-8 -*-
from odoo import api, fields, models
from odoo.exceptions import ValidationError


class OskiPartnerDocumentType(models.Model):
    _name = "oski.partner.document.type"
    _description = "Partner Document Type"
    _order = "sequence, name, id"

    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    warning_days = fields.Integer(
        string="Reminder Days", default=30, required=True,
        help="Number of days before the expiry date from which the document "
             "is shown as expiring and a reminder activity is planned.")
    active = fields.Boolean(default=True)
    note = fields.Text(string="Description", translate=True)

    @api.constrains("warning_days")
    def _check_warning_days(self):
        for doc_type in self:
            if doc_type.warning_days < 0:
                raise ValidationError(self.env._("The reminder days cannot be negative."))
