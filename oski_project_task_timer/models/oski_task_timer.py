import logging

from markupsafe import Markup, escape

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.misc import formatLang

_logger = logging.getLogger(__name__)



def format_duration(seconds):
    """30 h 05 min -> '30:05' (hours:minutes)."""
    minutes = int(seconds or 0) // 60
    return "%02d:%02d" % (minutes // 60, minutes % 60)


def format_hours(env, hours):
    """12.0 -> '12', 1.5 -> '1.5' (or '1,5'): a number of hours in the user's language, no clock format."""
    hours = float(hours or 0.0)
    digits = 0 if hours.is_integer() else (1 if round(hours, 1) == hours else 2)
    return formatLang(env, hours, digits=digits)


class OskiTaskTimer(models.Model):
    _name = "oski.task.timer"
    _description = "Task Timer"
    _order = "start desc, id desc"

    user_id = fields.Many2one(
        "res.users", string="Timer Owner", required=True, index=True,
        default=lambda self: self.env.user, ondelete="cascade")
    task_id = fields.Many2one(
        "project.task", string="Timed Task", required=True, index=True, ondelete="cascade")
    project_id = fields.Many2one(
        related="task_id.project_id", string="Timed Project", store=True)
    company_id = fields.Many2one(
        related="task_id.company_id", string="Timer Company", store=True)
    state = fields.Selection(
        [("running", "Running"), ("paused", "Paused"), ("stopped", "Stopped")],
        string="Timer Status", default="running", required=True, index=True)
    start = fields.Datetime(
        string="Started On", required=True, default=fields.Datetime.now)
    pause_start = fields.Datetime(string="Paused Since")
    paused_seconds = fields.Float(
        string="Paused Duration (s)", default=0.0,
        help="Total time spent in pause, in seconds, excluding the current pause.")
    stop_date = fields.Datetime(string="Stopped On")
    auto_stopped = fields.Boolean(string="Stopped Automatically", readonly=True)
    elapsed_seconds = fields.Integer(
        string="Elapsed Seconds", compute="_compute_elapsed_seconds",
        help="Running time, pauses excluded, computed on the server.")
    elapsed_hours = fields.Float(
        string="Elapsed Time", compute="_compute_elapsed_seconds",
        help="Running time, pauses excluded, in hours (shown as hours:minutes).")

    # Odoo 18: no models.UniqueIndex (19 only) and tools.create_unique_index
    # takes no WHERE clause (odoo/tools/sql.py:594): partial unique indexes in init()
    def init(self):
        super().init()
        self.env.cr.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS oski_task_timer__oski_one_open_timer_per_task
                ON oski_task_timer (user_id, task_id) WHERE state != 'stopped'
        """)
        self.env.cr.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS oski_task_timer__oski_one_running_timer_per_user
                ON oski_task_timer (user_id) WHERE state = 'running'
        """)

    # ------------------------------------------------------------------
    # computes
    # ------------------------------------------------------------------
    @api.depends("task_id", "user_id")
    def _compute_display_name(self):
        for timer in self:
            timer.display_name = "%s - %s" % (timer.task_id.name or "", timer.user_id.name or "")

    @api.depends("state", "start", "pause_start", "paused_seconds", "stop_date")
    def _compute_elapsed_seconds(self):
        now = fields.Datetime.now()
        for timer in self:
            timer.elapsed_seconds = timer._oski_elapsed(now)
            timer.elapsed_hours = timer.elapsed_seconds / 3600.0

    def _oski_elapsed(self, now=None):
        self.ensure_one()
        if not self.start:
            return 0
        if self.state == "paused" and self.pause_start:
            end = self.pause_start
        elif self.state == "stopped" and self.stop_date:
            end = self.stop_date
        else:
            end = now or fields.Datetime.now()
        return max(0, int((end - self.start).total_seconds() - (self.paused_seconds or 0.0)))

    # ------------------------------------------------------------------
    # ORM
    # ------------------------------------------------------------------
    # Timers are an audit trail read by approvers: nobody writes them
    # directly. The task buttons, the stop dialog and the cron check the
    # owner first, then write with sudo().
    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            raise AccessError(_("Timers are started from the task, with the Start Timer button."))
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su:
            raise AccessError(_("Timers are driven from the task buttons only."))
        return super().write(vals)

    def _oski_check_owner(self):
        """A timer is driven by its owner only (managers just read)."""
        if self.env.su:
            return
        if any(timer.user_id != self.env.user for timer in self):
            raise AccessError(_("You can only pause or stop your own timers."))

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------
    @api.model
    def _oski_check_employee(self, task):
        """Same rule as timesheet creation (hr_timesheet/models/hr_timesheet.py
        create): an active employee of the user among the active companies;
        if he has several, the one of the task's company (or of the current
        company when the task has none)."""
        company = task.company_id or self.env.company
        employees = self.env["hr.employee.public"].search(
            [("user_id", "=", self.env.uid), ("company_id", "in", self.env.companies.ids)])
        companies = employees.company_id
        if not (len(companies) == 1 or company in companies):
            raise UserError(_(
                "Your user is not linked to an employee of %(company)s, so no timesheet "
                "can be recorded in your name. Ask your HR officer to link your user to an employee.",
                company=company.display_name))

    @api.model
    def _oski_open_timer(self, task):
        return self.search([
            ("user_id", "=", self.env.uid), ("task_id", "=", task.id),
            ("state", "!=", "stopped")], limit=1)

    def _oski_pause(self):
        self._oski_check_owner()
        now = fields.Datetime.now()
        for timer in self.filtered(lambda t: t.state == "running"):
            timer.sudo().write({"state": "paused", "pause_start": now})
        # the unique index "one running timer per user" is checked by SQL:
        # the pause must reach the database before another timer is created
        self.sudo().flush_recordset()

    def _oski_resume(self):
        self._oski_check_owner()
        now = fields.Datetime.now()
        for timer in self.filtered(lambda t: t.state == "paused"):
            # owner checked above; sudo so that a timer of a company that is
            # not active in the switcher is paused too (unique index per user)
            others = self.sudo().search([
                ("user_id", "=", timer.user_id.id), ("state", "=", "running"), ("id", "!=", timer.id)])
            others._oski_pause()
            paused = (now - timer.pause_start).total_seconds() if timer.pause_start else 0.0
            timer.sudo().write({
                "state": "running", "pause_start": False,
                "paused_seconds": (timer.paused_seconds or 0.0) + max(0.0, paused),
            })

    def _oski_stop(self, auto=False):
        self._oski_check_owner()
        now = fields.Datetime.now()
        for timer in self.filtered(lambda t: t.state != "stopped"):
            vals = {"state": "stopped", "stop_date": now, "auto_stopped": auto}
            if timer.state == "paused":
                # freeze the elapsed time where the pause started
                vals["stop_date"] = timer.pause_start or now
            timer.sudo().write(vals)

    # ------------------------------------------------------------------
    # actions
    # ------------------------------------------------------------------
    def action_pause(self):
        self._oski_check_owner()
        self._oski_pause()
        return True

    def action_resume(self):
        self._oski_check_owner()
        self._oski_resume()
        return True

    def action_stop(self):
        """Freeze the timer and open the confirmation of the timesheet line."""
        self.ensure_one()
        self._oski_check_owner()
        if self.state == "stopped":
            raise UserError(_("This timer is already stopped."))
        self._oski_check_employee(self.task_id)
        self._oski_pause()
        return {
            "type": "ir.actions.act_window",
            "name": _("Record Time"),
            "res_model": "oski.task.timer.stop",
            "view_mode": "form",
            "target": "new",
            "context": {"default_oski_timer_id": self.id},
        }

    # ------------------------------------------------------------------
    # cron
    # ------------------------------------------------------------------
    @api.model
    def _oski_cron_auto_stop(self):
        """Stop forgotten timers: no timesheet line, an activity for the owner.

        - running timers past the company maximum;
        - open (running or paused) timers whose task was archived.
        """
        now = fields.Datetime.now()
        timers = self.sudo().with_context(active_test=False).search([("state", "!=", "stopped")])
        for timer in timers:
            elapsed = timer._oski_elapsed(now)
            if not timer.task_id.active:
                timer._oski_auto_stop(elapsed, reason="archived")
                continue
            if timer.state != "running":
                continue
            company = timer.company_id or timer.user_id.company_id
            max_hours = company.oski_timer_max_hours
            if not max_hours or max_hours <= 0 or elapsed < max_hours * 3600:
                continue
            timer._oski_auto_stop(elapsed, reason="limit", max_hours=max_hours)
        return True

    def _oski_auto_stop(self, elapsed, reason, max_hours=0.0):
        """Stop without any timesheet line; tell the owner, in his language."""
        self.ensure_one()
        self._oski_stop(auto=True)
        timer = self.with_context(lang=self.user_id.lang or self.env.lang)
        env = timer.env  # env._(...) literally, so that the strings reach the .pot
        if reason == "archived":
            first = env._("Your timer on this task was stopped automatically after %(elapsed)s "
                         "because the task was archived.", elapsed=format_duration(elapsed))
        elif float(max_hours) == 1.0:  # singular: its own sentence, translated as a whole
            first = env._("Your timer on this task ran for %(elapsed)s and was stopped "
                         "automatically after 1 hour.",
                         elapsed=format_duration(elapsed))
        else:
            first = env._("Your timer on this task ran for %(elapsed)s and was stopped "
                         "automatically after %(limit)s hours.",
                         elapsed=format_duration(elapsed),
                         limit=format_hours(env, max_hours))
        note = Markup("<p>%s</p><p>%s</p>") % (
            escape(first),
            escape(env._("No timesheet line was created: record the time you really "
                        "spent from the Timesheets tab.")),
        )
        timer.task_id.with_context(active_test=False).activity_schedule(
            "mail.mail_activity_data_todo",
            user_id=timer.user_id.id,
            summary=env._("Forgotten timer stopped"),
            note=note,
        )
        _logger.info("Task timer %s auto-stopped (%s) after %s s", timer.id, reason, elapsed)
