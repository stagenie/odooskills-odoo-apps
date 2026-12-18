from odoo import api, fields, models
from odoo.exceptions import ValidationError


class OskiQuotationFollowupStep(models.Model):
    _name = "oski.quotation.followup.step"
    _description = "Quotation Follow-up Step"
    _order = "sequence, id"

    sequence = fields.Integer(default=10)
    name = fields.Char(string="Step", required=True, translate=True)
    days_after_sent = fields.Integer(
        string="Days After Sending", required=True, default=3,
        help="The email is sent when this number of days has passed since "
             "the quotation was sent (or sent again).")
    mail_template_id = fields.Many2one(
        "mail.template", string="Email Template", required=True,
        domain=[("model", "=", "sale.order")], ondelete="restrict")
    company_id = fields.Many2one(
        "res.company", string="Company",
        help="Leave empty to use this step for every company.")
    active = fields.Boolean(default=True)

    @api.constrains("days_after_sent")
    def _check_days_after_sent(self):
        for step in self:
            if step.days_after_sent <= 0:
                raise ValidationError(self.env._(
                    "The delay of a follow-up step must be at least one day."))
