from odoo import _, api, fields, models
from odoo.exceptions import UserError


class ProjectTask(models.Model):
    _inherit = "project.task"

    oski_timer_state = fields.Selection(
        [("running", "Running"), ("paused", "Paused")],
        string="My Timer Status", compute="_compute_oski_timer",
        help="State of your own timer on this task.")
    oski_timer_elapsed = fields.Integer(
        string="My Timer Seconds", compute="_compute_oski_timer")

    @api.depends_context("uid")
    def _compute_oski_timer(self):
        self.oski_timer_state = False
        self.oski_timer_elapsed = 0
        Timer = self.env["oski.task.timer"]
        task_ids = [tid for tid in self._origin.ids if tid]
        if not task_ids or not Timer.has_access("read"):
            return
        now = fields.Datetime.now()
        timers = Timer.search([
            ("user_id", "=", self.env.uid), ("task_id", "in", task_ids),
            ("state", "!=", "stopped")])
        by_task = {timer.task_id.id: timer for timer in timers}
        for task in self:
            timer = by_task.get(task._origin.id)
            if timer:
                task.oski_timer_state = timer.state
                task.oski_timer_elapsed = timer._oski_elapsed(now)

    def _oski_my_timer(self):
        self.ensure_one()
        timer = self.env["oski.task.timer"]._oski_open_timer(self)
        if not timer:
            raise UserError(_("You have no timer on the task %(task)s.", task=self.display_name))
        return timer

    def action_oski_timer_start(self):
        """Start (or resume) your timer on this task; your running timer on
        another task is paused. Clicking twice does nothing more."""
        Timer = self.env["oski.task.timer"]
        for task in self:
            task.check_access("read")
            if not task.active:
                raise UserError(_("The task %(task)s is archived: no timer on it.",
                                  task=task.display_name))
            if not task.project_id:
                raise UserError(_("A timer needs a task that belongs to a project."))
            if not task.allow_timesheets:
                raise UserError(_("Timesheets are not enabled on the project %(project)s.",
                                  project=task.project_id.display_name))
            timer = Timer._oski_open_timer(task)
            if timer.state == "running":
                continue
            Timer._oski_check_employee(task)
            if timer:
                timer._oski_resume()
            else:
                # own running timer, whatever the active companies: the
                # unique index "one running timer per user" ignores them
                Timer.sudo().search([("user_id", "=", self.env.uid), ("state", "=", "running")])._oski_pause()
                # checks done above, for the current user only
                Timer.sudo().create({"task_id": task.id, "user_id": self.env.uid})
        # the timer of another card may have been paused: reload the view
        return {"type": "ir.actions.client", "tag": "soft_reload"}

    def action_oski_timer_pause(self):
        for task in self:
            task._oski_my_timer().action_pause()
        return True

    def action_oski_timer_resume(self):
        for task in self:
            if not task.active:
                raise UserError(_("The task %(task)s is archived: no timer on it.",
                                  task=task.display_name))
            task._oski_my_timer().action_resume()
        return {"type": "ir.actions.client", "tag": "soft_reload"}

    def action_oski_timer_stop(self):
        self.ensure_one()
        return self._oski_my_timer().action_stop()
