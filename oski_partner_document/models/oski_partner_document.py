# -*- coding: utf-8 -*-
import logging
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError

_logger = logging.getLogger(__name__)

REMINDER_ACTIVITY = "oski_partner_document.mail_activity_type_document_expiry"


class OskiPartnerDocument(models.Model):
    _name = "oski.partner.document"
    _description = "Partner Document"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "expiry_date, id desc"
    _check_company_auto = True
    _rec_names_search = ["number", "partner_id.name", "type_id.name"]

    partner_id = fields.Many2one(
        "res.partner", string="Contact", required=True, index=True,
        ondelete="cascade", tracking=True, check_company=True)
    commercial_partner_id = fields.Many2one(
        "res.partner", string="Commercial Entity", related="partner_id.commercial_partner_id",
        store=True, index=True)
    type_id = fields.Many2one(
        "oski.partner.document.type", string="Document Type", required=True,
        ondelete="restrict", tracking=True)
    number = fields.Char(string="Document Number", tracking=True)
    issue_date = fields.Date(string="Issue Date", tracking=True)
    expiry_date = fields.Date(string="Expiry Date", tracking=True, index=True)
    attachment_ids = fields.Many2many(
        "ir.attachment", "oski_partner_document_attachment_rel", "document_id", "attachment_id",
        string="Files", copy=False)
    user_id = fields.Many2one(
        "res.users", string="Responsible", default=lambda self: self.env.user,
        tracking=True, domain="[('share', '=', False)]")
    state = fields.Selection(
        [("valid", "Valid"), ("expiring", "Expiring Soon"),
         ("expired", "Expired"), ("no_expiry", "No Expiry")],
        string="Validity", compute="_compute_state", store=True, index=True, tracking=True)
    company_id = fields.Many2one(
        "res.company", string="Company", required=True, index=True,
        default=lambda self: self.env.company)
    active = fields.Boolean(default=True)
    note = fields.Text(string="Notes")
    oski_can_edit = fields.Boolean(
        string="Can Edit Document", compute="_compute_oski_can_edit")
    oski_reminder_expiry = fields.Date(
        string="Reminder Planned For", copy=False, readonly=True,
        help="Expiry date for which the reminder activity was already planned.")

    # protected fields: set by the system only
    _PROTECTED_FIELDS = ("state", "oski_reminder_expiry")

    @api.depends("expiry_date", "type_id.warning_days")
    def _compute_state(self):
        today = fields.Date.today()
        for doc in self:
            if not doc.expiry_date:
                doc.state = "no_expiry"
            elif doc.expiry_date < today:
                doc.state = "expired"
            elif doc.expiry_date <= today + timedelta(days=doc.type_id.warning_days):
                doc.state = "expiring"
            else:
                doc.state = "valid"

    @api.depends("user_id")
    @api.depends_context("uid")
    def _compute_oski_can_edit(self):
        is_manager = self.env.user.has_group("base.group_partner_manager")
        for doc in self:
            doc.oski_can_edit = (
                self.env.su or is_manager or not doc._origin.id
                or doc._origin.user_id == self.env.user)

    @api.depends("type_id", "number", "partner_id")
    def _compute_display_name(self):
        for doc in self:
            name = " ".join(filter(None, [doc.type_id.name, doc.number]))
            if doc.partner_id:
                name = "%s - %s" % (name, doc.partner_id.display_name) if name else doc.partner_id.display_name
            doc.display_name = name

    @api.constrains("issue_date", "expiry_date")
    def _check_dates(self):
        for doc in self:
            if doc.issue_date and doc.expiry_date and doc.expiry_date < doc.issue_date:
                raise ValidationError(self.env._("The expiry date cannot be before the issue date."))

    # CRUD ---------------------------------------------------------------
    def _check_protected_fields(self, vals_list):
        if self.env.su:
            return
        for vals in vals_list:
            forbidden = [fname for fname in self._PROTECTED_FIELDS if fname in vals]
            if forbidden:
                raise AccessError(self.env._(
                    "These fields are set by the system only: %(fields)s",
                    fields=", ".join(forbidden)))

    @api.model_create_multi
    def create(self, vals_list):
        self._check_protected_fields(vals_list)
        documents = super().create(vals_list)
        documents._oski_link_attachments()
        return documents

    def write(self, vals):
        self._check_protected_fields([vals])
        if "expiry_date" in vals:
            new_expiry = fields.Date.to_date(vals["expiry_date"]) or False
            changed = self.filtered(lambda doc: doc.expiry_date != new_expiry)
        else:
            changed = self.browse()
        res = super().write(vals)
        if changed:
            changed._oski_reset_reminder()
        if "attachment_ids" in vals:
            self._oski_link_attachments()
        return res

    def _oski_link_attachments(self):
        """Attach the uploaded files to the document, so that reading them
        needs read access on the document (ir.attachment checks res_model /
        res_id). Files already linked to another record are left as they are.
        No sudo: the current user must be allowed to change the files."""
        for doc in self:
            loose = doc.attachment_ids.filtered(
                lambda att: not att.res_id and att.res_model in (False, self._name))
            if loose:
                loose.write({"res_model": self._name, "res_id": doc.id})

    def _oski_reset_reminder(self):
        """The expiry date changed (renewal): the planned reminder no longer
        applies; the daily job plans a new one if needed."""
        activity_type = self.env.ref(REMINDER_ACTIVITY, raise_if_not_found=False)
        if activity_type:
            self.env["mail.activity"].sudo().search([
                ("res_model", "=", self._name),
                ("res_id", "in", self.ids),
                ("activity_type_id", "=", activity_type.id),
            ]).unlink()
        self.sudo().write({"oski_reminder_expiry": False})

    # scheduled action ---------------------------------------------------
    @api.model
    def _cron_expiry_reminders(self):
        """Daily: recompute the validity (it depends on today), then plan one
        reminder activity per expiring or expired document."""
        # 'expired' cannot change while time moves forward; a new expiry date
        # recomputes through the depends of the compute
        documents = self.with_context(active_test=False).search([
            ("expiry_date", "!=", False), ("state", "!=", "expired")])
        self.env.add_to_compute(self._fields["state"], documents)
        documents._recompute_recordset(["state"])
        self.env.flush_all()
        self._oski_plan_reminders()

    def _oski_reminder_user(self):
        """Who receives the reminder: the responsible user if active, allowed
        on the document's company and able to read it; otherwise the first
        active contact manager of that company (by id); otherwise nobody."""
        self.ensure_one()

        def eligible(user):
            return (user and user.active and not user.share
                    and self.company_id in user.company_ids
                    and self.with_user(user).with_company(self.company_id).has_access("read"))

        if eligible(self.user_id):
            return self.user_id
        managers = self.env["res.users"].sudo().search([
            ("all_group_ids", "in", self.env.ref("base.group_partner_manager").id),
            ("company_ids", "in", self.company_id.id),
            ("share", "=", False),
        ], order="id")
        return next((user for user in managers if eligible(user)), self.env["res.users"])

    def _oski_plan_reminders(self):
        activity_type = self.env.ref(REMINDER_ACTIVITY, raise_if_not_found=False)
        if not activity_type:
            _logger.warning("Partner documents: reminder activity type is missing")
            return
        candidates = self.search([
            ("state", "in", ("expiring", "expired")),
            ("partner_id.active", "=", True),
        ]).filtered(lambda doc: doc.oski_reminder_expiry != doc.expiry_date
                    and doc.partner_id.active)
        if not candidates:
            return
        open_ids = set(self.env["mail.activity"].sudo().search([
            ("res_model", "=", self._name),
            ("res_id", "in", candidates.ids),
            ("activity_type_id", "=", activity_type.id),
        ]).mapped("res_id"))
        today = fields.Date.today()
        planned = self.browse()
        for doc in candidates:
            if doc.id not in open_ids:
                user = doc._oski_reminder_user()
                if not user:
                    _logger.warning(
                        "Partner documents: no user to remind for document %s (id %s), "
                        "company %s: no eligible responsible nor contact manager",
                        doc.display_name, doc.id, doc.company_id.name)
                    continue
                # quick update: no "activity assigned" email per reminder
                lang_doc = doc.with_context(lang=user.lang or self.env.lang,
                                            mail_activity_quick_update=True)
                lang_doc.activity_schedule(
                    REMINDER_ACTIVITY,
                    date_deadline=max(doc.expiry_date, today),
                    summary=lang_doc.env._("%(document)s expires on %(date)s",
                                           document=lang_doc.type_id.name,
                                           date=fields.Date.to_string(doc.expiry_date)),
                    user_id=user.id,
                )
            planned |= doc
        # one write per expiry date
        for expiry in set(planned.mapped("expiry_date")):
            planned.filtered(lambda doc: doc.expiry_date == expiry).sudo().write(
                {"oski_reminder_expiry": expiry})
