from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_compare


class OskiTaskTimerStop(models.TransientModel):
    _name = "oski.task.timer.stop"
    _description = "Stop a Task Timer"

    oski_timer_id = fields.Many2one(
        "oski.task.timer", string="Timer to Stop", required=True, ondelete="cascade")
    oski_task_id = fields.Many2one(related="oski_timer_id.task_id", string="Task Timed")
    oski_elapsed = fields.Char(string="Measured Time", compute="_compute_oski_elapsed")
    oski_duration = fields.Float(
        string="Time to Record", compute="_compute_oski_defaults", store=True, readonly=False,
        help="Measured time rounded up to the step set in the Timesheets settings. "
             "You may correct it before recording.")
    oski_description = fields.Char(
        string="Timesheet Description", compute="_compute_oski_defaults",
        store=True, readonly=False)
    oski_date = fields.Date(
        string="Timesheet Date", required=True, default=fields.Date.context_today)

    @api.depends("oski_timer_id")
    def _compute_oski_elapsed(self):
        for wizard in self:
            timer = wizard.oski_timer_id
            seconds = timer._oski_elapsed() if timer else 0
            minutes = seconds // 60
            wizard.oski_elapsed = "%02d:%02d:%02d" % (minutes // 60, minutes % 60, seconds % 60)

    @api.depends("oski_timer_id")
    def _compute_oski_defaults(self):
        for wizard in self:
            timer = wizard.oski_timer_id
            seconds = timer._oski_elapsed() if timer else 0
            company = timer.company_id or self.env.company
            wizard.oski_duration = company._oski_timer_round(seconds)
            wizard.oski_description = timer.task_id.name or ""

    def action_confirm(self):
        self.ensure_one()
        timer = self.oski_timer_id
        timer._oski_check_owner()
        if timer.state == "stopped":
            raise UserError(_("This timer is already stopped."))
        if float_compare(self.oski_duration, 0.0, precision_digits=4) <= 0:
            raise UserError(_("Nothing to record: the duration is zero. "
                              "Discard the timer instead."))
        if not (self.oski_description or "").strip():
            raise UserError(_("Please describe what you did."))
        timer._oski_check_employee(timer.task_id)
        # normal timesheet creation, as the current user: hr_timesheet picks
        # the user's employee and applies its own access rules
        self.env["account.analytic.line"].create({
            "task_id": timer.task_id.id,
            "project_id": timer.task_id.project_id.id,
            "name": self.oski_description.strip(),
            "date": self.oski_date,
            "unit_amount": self.oski_duration,
        })
        timer._oski_stop()
        return {"type": "ir.actions.act_window_close"}

    def action_discard(self):
        self.ensure_one()
        timer = self.oski_timer_id
        timer._oski_check_owner()
        timer._oski_stop()
        return {"type": "ir.actions.act_window_close"}
