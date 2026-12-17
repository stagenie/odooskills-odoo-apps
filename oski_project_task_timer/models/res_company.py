import math

from odoo import fields, models

TIMER_STEPS = [("1", "1 minute"), ("5", "5 minutes"), ("15", "15 minutes")]


class ResCompany(models.Model):
    _inherit = "res.company"

    oski_timer_step = fields.Selection(
        TIMER_STEPS, string="Task Timer Rounding", default="5", required=True,
        help="A stopped timer is rounded up to this step before it becomes a timesheet line.")
    oski_timer_max_hours = fields.Float(
        string="Task Timer Auto-Stop (Hours)", default=12.0,
        help="A timer running longer than this is stopped automatically, "
             "without any timesheet line; its owner receives an activity.")

    def _oski_timer_round(self, seconds):
        """Return ``seconds`` rounded up to the company step, in hours."""
        self.ensure_one()
        if not seconds or seconds <= 0:
            return 0.0
        step = int(self.oski_timer_step or "5")
        minutes = math.ceil(seconds / 60.0 / step) * step
        return minutes / 60.0
