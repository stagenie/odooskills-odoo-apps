import logging

from markupsafe import Markup

from odoo import api, fields, models
from odoo.fields import Domain

_logger = logging.getLogger(__name__)


class SaleOrder(models.Model):
    _inherit = "sale.order"

    oski_sent_date = fields.Datetime(
        string="Quotation Sent On", readonly=True, copy=False,
        help="When the quotation was sent to the customer, or sent again. "
             "The follow-up delays count from this moment.")
    oski_followup_level = fields.Integer(
        string="Follow-ups Sent", readonly=True, copy=False,
        help="Number of follow-up emails already sent for this quotation.")
    oski_last_followup_date = fields.Date(
        string="Last Follow-up On", readonly=True, copy=False)
    oski_no_followup = fields.Boolean(
        string="No Follow-up", copy=False,
        help="Tick to stop the automatic customer follow-up of this quotation.")
    oski_no_email_noted = fields.Boolean(
        string="No-Email Note Posted", copy=False, readonly=True)

    # -- Sent / re-sent detection ------------------------------------------

    def write(self, vals):
        """Stamp the quotation when it enters the `sent` state.

        Both "Send by email" (the core posts the message with `mark_so_as_sent`
        and writes the state) and "Mark as sent" end in a `state` write, so
        this one hook covers them. It also covers a quotation brought back to
        draft and sent again.
        """
        entering = self.browse()
        if vals.get("state") == "sent":
            entering = self.filtered(lambda order: order.state != "sent")
        res = super().write(vals)
        if entering:
            entering._oski_reset_followup()
        return res

    def message_post(self, **kwargs):
        """Sending the email again from a quotation already `sent`.

        The state does not change then, so `write` never fires; the core
        wizard however always posts with `mark_so_as_sent`, which is the
        narrowest signal that a quotation email just left. The follow-up
        email posts without that key, so it never resets itself.
        """
        again = self.browse()
        if self.env.context.get("mark_so_as_sent"):
            again = self.filtered(lambda order: order.state == "sent")
        res = super().message_post(**kwargs)
        if again:
            again._oski_reset_followup()
        return res

    def _oski_reset_followup(self):
        self.write({
            "oski_sent_date": fields.Datetime.now(),
            "oski_followup_level": 0,
            "oski_last_followup_date": False,
            "oski_no_email_noted": False,
        })

    # -- Scheduled action ---------------------------------------------------

    @api.model
    def _oski_cron_followup(self):
        today = fields.Date.context_today(self)
        for company in self.env["res.company"].search([]):
            steps = self.env["oski.quotation.followup.step"].search([
                ("company_id", "in", [False, company.id]),
            ], order="sequence, id")
            if not steps:
                continue
            orders = self.with_company(company).search(
                self._oski_followup_domain(company, today))
            for order in orders:
                try:
                    with self.env.cr.savepoint():
                        order._oski_followup_one(steps, today)
                except Exception:  # noqa: BLE001 - one bad quotation must not stop the run
                    _logger.exception(
                        "Quotation follow-up failed for %s", order.display_name)
        return True

    @api.model
    def _oski_followup_domain(self, company, today):
        return Domain([
            ("company_id", "=", company.id),
            ("state", "=", "sent"),
            ("oski_no_followup", "=", False),
            ("oski_sent_date", "!=", False),
            "|", ("validity_date", "=", False), ("validity_date", ">=", today),
            "|", ("oski_last_followup_date", "=", False),
            ("oski_last_followup_date", "!=", today),
        ])

    def _oski_followup_one(self, steps, today):
        self.ensure_one()
        own = steps.filtered(
            lambda step: not step.company_id or step.company_id == self.company_id)
        if self.oski_followup_level >= len(own):
            return False
        step = own[self.oski_followup_level]
        due_on = fields.Date.add(
            fields.Datetime.context_timestamp(self, self.oski_sent_date).date(),
            days=step.days_after_sent)
        if due_on > today:
            return False
        if self._oski_customer_replied():
            return False
        if not self.partner_id.email:
            if not self.oski_no_email_noted:
                self.message_post(
                    body=Markup("<p>%s</p>") % self.env._(
                        "Follow-up skipped: the customer has no email address."),
                    subtype_xmlid="mail.mt_note")
                self.oski_no_email_noted = True
            return False
        self._oski_send_followup(step)
        self.write({
            "oski_followup_level": self.oski_followup_level + 1,
            "oski_last_followup_date": today,
        })
        return True

    def _oski_customer_replied(self):
        """An incoming message from someone who is not an internal user,
        posted since the quotation was sent."""
        self.ensure_one()
        messages = self.env["mail.message"].sudo().search([
            ("model", "=", "sale.order"),
            ("res_id", "=", self.id),
            ("message_type", "in", ("email", "comment")),
            ("date", ">=", self.oski_sent_date),
        ])
        for message in messages:
            users = message.author_id.with_context(active_test=False).user_ids
            if not users.filtered(lambda user: not user.share):
                return True
        return False

    def _oski_send_followup(self, step):
        self.ensure_one()
        return self.message_post_with_source(
            step.mail_template_id,
            message_type="comment",
            subtype_xmlid="mail.mt_comment",
        )
