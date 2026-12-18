from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    oski_db_size_threshold_mb = fields.Float(
        string="Database Size Alert (MB)",
        config_parameter="oski_db_size_monitor.threshold_mb",
        default=0.0,
        help="When the daily snapshot exceeds this size, an activity is created for the administrator. 0 switches the alert off.",
    )
