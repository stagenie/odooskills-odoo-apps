# -*- coding: utf-8 -*-
from odoo import api, fields, models
from odoo.tools import split_every

PARAM = "oski_partner_firstname.order"
DEFAULT_ORDER = "first_last"
SYNC_KEY = "oski_name_sync"
BATCH_SIZE = 1000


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

    @api.onchange("oski_firstname", "oski_lastname")
    def _onchange_oski_names(self):
        for partner in self:
            if not partner.is_company and (partner.oski_firstname or partner.oski_lastname):
                partner.name = self._oski_compose_name(partner.oski_firstname, partner.oski_lastname)

    # ------------------------------------------------------------------
    # who is a person
    # ------------------------------------------------------------------
    # A partner is managed (split / composed) when it is a contact of a company
    # (parent_id), the partner of a user, or when its given / family name was
    # typed. A top-level partner created with a name only (quick create, import)
    # may be a company and keeps its name. The partners of res.company records
    # are never touched.

    @api.model
    def _oski_company_partner_ids(self):
        return set(self.env["res.company"].sudo().with_context(
            active_test=False).search([]).partner_id.ids)

    @api.model
    def _oski_user_partner_ids(self):
        self.env["res.users"].flush_model(["partner_id"])
        self.env.cr.execute("SELECT DISTINCT partner_id FROM res_users")
        return {row[0] for row in self.env.cr.fetchall()}

    @api.model
    def _oski_vals_is_company(self, vals):
        """is_company is computed in 20 (own commercial entity with a VAT number),
        so a value passed in vals is ignored by the core: follow its rule."""
        vat = vals.get("vat")
        return bool(vat) and vat not in ("/", "na", "NA") and not vals.get("parent_id")

    def _oski_is_company_after(self, vals):
        self.ensure_one()
        if "vat" in vals or "parent_id" in vals:
            return self._oski_vals_is_company({
                "vat": vals.get("vat", self.vat),
                "parent_id": vals.get("parent_id", self.parent_id.id)})
        return self.is_company

    # ------------------------------------------------------------------
    # ORM
    # ------------------------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.context.get(SYNC_KEY):
            order = self._oski_get_order()
            default_parent = self.env.context.get("default_parent_id")
            new_list = []
            for vals in vals_list:
                vals = dict(vals)
                if not self._oski_vals_is_company(vals):
                    if vals.get("oski_firstname") or vals.get("oski_lastname"):
                        vals["name"] = self._oski_compose_name(
                            vals.get("oski_firstname"), vals.get("oski_lastname"), order)
                    elif vals.get("name") and vals.get("parent_id", default_parent):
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
        company_partner_ids = self._oski_company_partner_ids()
        res = True
        for partner in self:
            pvals = dict(vals)
            if partner.id not in company_partner_ids and not partner._oski_is_company_after(pvals):
                managed = bool(partner.oski_firstname or partner.oski_lastname)
                person = managed or bool(pvals.get("parent_id", partner.parent_id)) \
                    or bool(partner.with_context(active_test=False).user_ids)
                if has_fl:
                    first = pvals.get("oski_firstname", partner.oski_firstname)
                    last = pvals.get("oski_lastname", partner.oski_lastname)
                    name = self._oski_compose_name(first, last, order)
                    if name:
                        pvals["name"] = name
                elif pvals.get("name"):
                    if person:
                        pvals["oski_firstname"], pvals["oski_lastname"] = \
                            self._oski_split_name(pvals["name"], order)
                elif "name" not in pvals and not managed and person and partner.name:
                    # became a contact of a company, or a company turned into a person
                    pvals["oski_firstname"], pvals["oski_lastname"] = \
                        self._oski_split_name(partner.name, order)
            res = super(ResPartner, partner).write(pvals) and res
        return res

    def copy_data(self, default=None):
        vals_list = super().copy_data(default=default)
        default = default or {}
        explicit_oski = "oski_firstname" in default or "oski_lastname" in default
        for partner, vals in zip(self, vals_list):
            if partner.is_company or explicit_oski \
                    or not (partner.oski_firstname or partner.oski_lastname):
                continue
            if "name" in default:
                # explicit name wins: split it for the copy
                vals["oski_firstname"], vals["oski_lastname"] = \
                    self._oski_split_name(default["name"])
            elif partner.oski_lastname:
                vals["oski_lastname"] = self.env._("%s (copy)", partner.oski_lastname)
                vals.pop("name", None)
        return vals_list

    # ------------------------------------------------------------------
    # bulk operations (install hook, name order change)
    # ------------------------------------------------------------------
    @api.model
    def _oski_split_existing(self):
        """Split the contacts of companies and the partners of users that have a
        name but no given / family name yet (SQL, by batches)."""
        Partner = self.env["res.partner"].with_context(active_test=False)
        partners = Partner.search_fetch([
            ("is_company", "=", False), ("name", "!=", False),
            ("oski_firstname", "=", False), ("oski_lastname", "=", False),
            ("id", "not in", list(self._oski_company_partner_ids())),
            "|", ("parent_id", "!=", False),
            ("id", "in", list(self._oski_user_partner_ids())),
        ], ["name"])
        order = self._oski_get_order()
        rows = []
        for partner in partners:
            first, last = self._oski_split_name(partner.name, order)
            rows.append((partner.id, first or None, last or None))
        for batch in split_every(BATCH_SIZE, rows):
            ids, firsts, lasts = zip(*batch)
            self.env.cr.execute("""
                UPDATE res_partner
                   SET oski_firstname = v.first, oski_lastname = v.last
                  FROM unnest(%s::int[], %s::varchar[], %s::varchar[]) AS v(id, first, last)
                 WHERE res_partner.id = v.id
            """, [list(ids), list(firsts), list(lasts)])
        Partner.invalidate_model(["oski_firstname", "oski_lastname"])
        return len(rows)

    @api.model
    def _oski_recompose_all(self, previous_order):
        """Rebuild the name of the managed partners after an order change.

        Only names still in the module's format (built with the previous order)
        are rewritten: a name changed by other means is left alone. Runs as
        superuser (every company) by batches."""
        Partner = self.env["res.partner"].sudo().with_context(
            active_test=False, **{SYNC_KEY: True})
        order = self._oski_get_order()
        ids = Partner.search([
            ("is_company", "=", False),
            ("id", "not in", list(self._oski_company_partner_ids())),
            "|", ("oski_firstname", "!=", False), ("oski_lastname", "!=", False),
        ], order="id").ids
        count = 0
        for batch_ids in split_every(BATCH_SIZE, ids):
            for partner in Partner.browse(batch_ids):
                first, last = partner.oski_firstname, partner.oski_lastname
                if partner.name != self._oski_compose_name(first, last, previous_order):
                    continue
                name = self._oski_compose_name(first, last, order)
                if name and name != partner.name:
                    partner.write({"name": name})
                    count += 1
            Partner.env.flush_all()
            Partner.invalidate_model()
        return count
