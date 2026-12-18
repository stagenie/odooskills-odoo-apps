# -*- coding: utf-8 -*-
from odoo import api, fields, models

PARAM = "oski_partner_firstname.order"
DEFAULT_ORDER = "first_last"
SYNC_KEY = "oski_name_sync"


class ResPartner(models.Model):
    _inherit = "res.partner"

    oski_firstname = fields.Char(string="Given Name", index="trigram")
    oski_lastname = fields.Char(string="Family Name", index="trigram")

    # ------------------------------------------------------------------
    # compose / split
    # ------------------------------------------------------------------
    @api.model
    def _oski_get_order(self):
        order = self.env["ir.config_parameter"].sudo().get_str(PARAM, DEFAULT_ORDER)
        return order or DEFAULT_ORDER

    @api.model
    def _oski_compose_name(self, first, last, order=None):
        first = (first or "").strip()
        last = (last or "").strip()
        order = order or self._oski_get_order()
        if order == "last_first":
            parts = [last, first]
        elif order == "last_comma_first":
            return ", ".join(p for p in (last, first) if p)
        else:
            parts = [first, last]
        return " ".join(p for p in parts if p)

    @api.model
    def _oski_split_name(self, name, order=None):
        """Return (first, last) for a full name."""
        name = " ".join((name or "").split())
        order = order or self._oski_get_order()
        if not name:
            return "", ""
        if order == "last_comma_first":
            if "," in name:
                last, first = name.split(",", 1)
                return first.strip(), last.strip()
            return "", name
        words = name.split(" ")
        if len(words) == 1:
            return "", name
        if order == "last_first":
            return " ".join(words[1:]), words[0]
        return " ".join(words[:-1]), words[-1]

    @api.model
    def _oski_vals_is_company(self, vals):
        """is_company is computed in 20 (own commercial entity with a VAT number),
        so a value passed in vals is ignored by the core: follow its rule."""
        vat = vals.get("vat")
        return bool(vat) and vat not in ("/", "na", "NA") and not vals.get("parent_id")

    @api.onchange("oski_firstname", "oski_lastname")
    def _onchange_oski_names(self):
        for partner in self:
            if not partner.is_company and (partner.oski_firstname or partner.oski_lastname):
                partner.name = self._oski_compose_name(partner.oski_firstname, partner.oski_lastname)

    # ------------------------------------------------------------------
    # ORM
    # ------------------------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.context.get(SYNC_KEY):
            order = self._oski_get_order()
            new_list = []
            for vals in vals_list:
                vals = dict(vals)
                if not self._oski_vals_is_company(vals):
                    if vals.get("oski_firstname") or vals.get("oski_lastname"):
                        vals["name"] = self._oski_compose_name(
                            vals.get("oski_firstname"), vals.get("oski_lastname"), order)
                    elif vals.get("name"):
                        vals["oski_firstname"], vals["oski_lastname"] = \
                            self._oski_split_name(vals["name"], order)
                new_list.append(vals)
            vals_list = new_list
        return super().create(vals_list)

    def write(self, vals):
        if self.env.context.get(SYNC_KEY) or not (
                {"name", "oski_firstname", "oski_lastname", "vat", "parent_id"} & set(vals)):
            return super().write(vals)
        order = self._oski_get_order()
        has_fl = "oski_firstname" in vals or "oski_lastname" in vals
        res = True
        for partner in self:
            pvals = dict(vals)
            if "vat" in vals or "parent_id" in vals:
                company_after = self._oski_vals_is_company({
                    "vat": pvals.get("vat", partner.vat),
                    "parent_id": pvals.get("parent_id", partner.parent_id.id)})
            else:
                company_after = partner.is_company
            if not company_after:
                if has_fl:
                    first = pvals.get("oski_firstname", partner.oski_firstname)
                    last = pvals.get("oski_lastname", partner.oski_lastname)
                    name = self._oski_compose_name(first, last, order)
                    if name:
                        pvals["name"] = name
                elif pvals.get("name"):
                    pvals["oski_firstname"], pvals["oski_lastname"] = \
                        self._oski_split_name(pvals["name"], order)
                elif "name" not in pvals and not (partner.oski_firstname or partner.oski_lastname) \
                        and partner.name and partner.is_company:
                    # company turned into an individual
                    pvals["oski_firstname"], pvals["oski_lastname"] = \
                        self._oski_split_name(partner.name, order)
            res = super(ResPartner, partner).write(pvals) and res
        return res

    def copy_data(self, default=None):
        vals_list = super().copy_data(default=default)
        default = default or {}
        explicit_oski = "oski_firstname" in default or "oski_lastname" in default
        for partner, vals in zip(self, vals_list):
            if partner.is_company or explicit_oski or "oski_lastname" not in vals:
                continue
            if "name" in default:
                # explicit name wins: create splits it again
                vals.pop("oski_firstname", None)
                vals.pop("oski_lastname", None)
            elif partner.oski_lastname:
                vals["oski_lastname"] = self.env._("%s (copy)", partner.oski_lastname)
                vals.pop("name", None)
        return vals_list

    # ------------------------------------------------------------------
    # bulk operations
    # ------------------------------------------------------------------
    @api.model
    def _oski_split_existing(self):
        """Split every individual that has a name but no first/last name yet."""
        partners = self.with_context(active_test=False, **{SYNC_KEY: True}).search([
            ("is_company", "=", False), ("name", "!=", False),
            ("oski_firstname", "=", False), ("oski_lastname", "=", False)])
        order = self._oski_get_order()
        for partner in partners:
            first, last = self._oski_split_name(partner.name, order)
            partner.write({"oski_firstname": first, "oski_lastname": last})

    @api.model
    def _oski_recompose_all(self):
        """Rebuild the name of every individual that has a first or last name."""
        partners = self.with_context(active_test=False, **{SYNC_KEY: True}).search([
            ("is_company", "=", False),
            "|", ("oski_firstname", "!=", False), ("oski_lastname", "!=", False)])
        order = self._oski_get_order()
        for partner in partners:
            name = self._oski_compose_name(partner.oski_firstname, partner.oski_lastname, order)
            if name and name != partner.name:
                partner.write({"name": name})
