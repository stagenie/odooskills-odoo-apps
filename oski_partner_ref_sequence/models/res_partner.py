# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import UserError

SEQUENCE_CODE = "oski.partner.ref"


class ResPartner(models.Model):
    _inherit = "res.partner"

    oski_ref_duplicate = fields.Boolean(
        string="Duplicate Code",
        compute="_compute_oski_ref_duplicate",
        search="_search_oski_ref_duplicate",
    )

    @api.depends_context("uid", "allowed_company_ids")
    def _compute_oski_ref_duplicate(self):
        duplicates = self._oski_duplicate_refs()
        for partner in self:
            partner.oski_ref_duplicate = bool(partner.ref) and partner.ref in duplicates

    @api.model
    def _oski_duplicate_refs(self):
        """Codes used by more than one partner, among the partners the current
        user may read (record rules apply: partners of other companies are
        neither counted nor shown)."""
        groups = self.with_context(active_test=False)._read_group(
            [("ref", "!=", False)], ["ref"], having=[("__count", ">", 1)])
        return {ref for (ref,) in groups}

    @api.model
    def _search_oski_ref_duplicate(self, operator, value):
        if operator not in ("=", "!="):
            # 18 search methods cannot return NotImplemented (19 can)
            raise UserError(_("Operation not supported"))
        positive = (operator == "=") == bool(value)
        refs = list(self._oski_duplicate_refs())
        if positive:
            return [("ref", "in", refs)]
        return [("ref", "not in", refs)]

    def _oski_is_commercial_entity(self):
        self.ensure_one()
        return self.is_company or not self.parent_id

    def _oski_next_ref(self):
        self.ensure_one()
        company = self.company_id or self.env.company
        return self.env["ir.sequence"].sudo().with_company(company).next_by_code(SEQUENCE_CODE)

    def _oski_assign_missing_refs(self):
        for partner in self:
            if not partner.ref and partner._oski_is_commercial_entity():
                code = partner._oski_next_ref()
                if code:
                    partner.ref = code

    @api.model_create_multi
    def create(self, vals_list):
        partners = super().create(vals_list)
        if not self.env.context.get("_oski_no_partner_ref"):
            partners._oski_assign_missing_refs()
        return partners

    def copy_data(self, default=None):
        default = dict(default or {})
        default.setdefault("ref", False)
        return super().copy_data(default=default)

    def action_oski_assign_ref(self):
        """Give a code to the selected commercial entities that have none."""
        self._oski_assign_missing_refs()
        return True
