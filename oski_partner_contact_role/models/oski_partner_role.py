# -*- coding: utf-8 -*-
from odoo import api, fields, models
from odoo.exceptions import ValidationError


class OskiPartnerRole(models.Model):
    _name = "oski.partner.role"
    _description = "Contact Role"
    _order = "sequence, id"

    name = fields.Char(string="Role", required=True, translate=True)
    color = fields.Integer(string="Colour", default=1)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)

    _sql_constraints = [
        ("name_uniq", "UNIQUE(name)", "A contact role with this name already exists."),
    ]

    @api.constrains("name")
    def _check_name_unique_in_language(self):
        for role in self:
            name = (role.name or "").strip().casefold()
            others = self.with_context(active_test=False).search([("id", "!=", role.id)])
            if any((other.name or "").strip().casefold() == name for other in others):
                raise ValidationError(self.env._("A contact role with this name already exists."))
