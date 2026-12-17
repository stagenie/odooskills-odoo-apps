# -*- coding: utf-8 -*-
from odoo import fields, models


class OskiBackupLog(models.Model):
    _name = "oski.backup.log"
    _description = "Backup Log"
    _order = "date desc, id desc"
    _rec_name = "filename"

    config_id = fields.Many2one("oski.backup.config", string="Configuration", required=True,
                                ondelete="cascade", index=True)
    date = fields.Datetime(default=fields.Datetime.now, required=True, readonly=True)
    state = fields.Selection([("done", "Done"), ("failed", "Failed")], required=True, readonly=True)
    filename = fields.Char(readonly=True)
    size = fields.Integer(string="Size (bytes)", readonly=True)
    message = fields.Text(readonly=True)
    sftp_state = fields.Selection([("none", "Not sent"), ("done", "Sent"), ("failed", "Failed")],
                                  string="SFTP", default="none", required=True, readonly=True)
