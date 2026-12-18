from odoo import api, fields, models
from odoo.exceptions import ValidationError


class OskiAnnouncement(models.Model):
    _name = "oski.announcement"
    _description = "Internal announcement"
    _order = "create_date desc, id desc"

    name = fields.Char(string="Announcement title", required=True)
    body = fields.Html(string="Announcement text", sanitize=True)
    date_start = fields.Datetime(string="Shown from", help="Empty: shown as soon as saved.")
    date_end = fields.Datetime(string="Shown until", help="Empty: shown until archived.")
    group_ids = fields.Many2many(
        "res.groups", "oski_announcement_group_rel", "announcement_id", "group_id",
        string="Targeted groups",
        help="Empty: all internal users. Otherwise only members of one of these groups.")
    company_ids = fields.Many2many(
        "res.company", "oski_announcement_company_rel", "announcement_id", "company_id",
        string="Targeted companies",
        help="Empty: all companies. Otherwise only users whose current company is listed.")
    color = fields.Selection(
        [("info", "Information"), ("warning", "Warning"), ("danger", "Urgent")],
        string="Banner color", default="info", required=True)
    active = fields.Boolean(default=True)

    @api.constrains("date_start", "date_end")
    def _check_dates(self):
        for rec in self:
            if rec.date_start and rec.date_end and rec.date_end < rec.date_start:
                raise ValidationError(self.env._("The end of an announcement cannot be before its start."))

    @api.model
    def get_current_announcements(self):
        """Announcements in progress for the current internal user (list of dicts).

        Internal users have no access to the model itself: this method is the only
        way they read it. It uses sudo() on purpose, after checking the user is
        internal, with the targeting (groups, current company, dates) computed from
        the caller and only the returned fields fetched.
        """
        user = self.env.user
        if not user._is_internal():
            return []
        now = fields.Datetime.now()
        domain = [
            ("active", "=", True),
            "|", ("date_start", "=", False), ("date_start", "<=", now),
            "|", ("date_end", "=", False), ("date_end", ">=", now),
            "|", ("group_ids", "=", False), ("group_ids", "in", user.all_group_ids.ids),
            "|", ("company_ids", "=", False), ("company_ids", "in", self.env.company.ids),
        ]
        fetched = ["name", "body", "color", "write_date"]
        records = self.sudo().search_fetch(domain, fetched)
        return [{
            "id": rec.id,
            "name": rec.name,
            "body": rec.body or "",
            "color": rec.color,
            "write_date": fields.Datetime.to_string(rec.write_date),
        } for rec in records]
