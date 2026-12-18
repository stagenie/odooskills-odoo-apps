# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

MIN_SECONDS = 10


class IrActionsActWindow(models.Model):
    _inherit = "ir.actions.act_window"

    oski_auto_refresh_seconds = fields.Integer(
        string="Auto refresh (seconds)",
        default=0,
        help="List and kanban views of this action reload by themselves at this "
        "interval. 0 means no refresh, otherwise at least 10 seconds. The reload "
        "is skipped while the tab is hidden, a record is being edited or records "
        "are selected.",
    )

    @api.constrains("oski_auto_refresh_seconds")
    def _check_oski_auto_refresh_seconds(self):
        for action in self:
            seconds = action.oski_auto_refresh_seconds
            if seconds != 0 and seconds < MIN_SECONDS:
                raise ValidationError(_(
                    "The auto refresh interval must be 0 (no refresh) or at least "
                    "%(min)s seconds.", min=MIN_SECONDS))

    def _get_readable_fields(self):
        return super()._get_readable_fields() | {"oski_auto_refresh_seconds"}
