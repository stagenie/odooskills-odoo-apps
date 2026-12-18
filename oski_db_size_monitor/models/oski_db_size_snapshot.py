from datetime import timedelta

from odoo import api, fields, models

PARAM_THRESHOLD = "oski_db_size_monitor.threshold_mb"
RETENTION_DAYS = 365
MB = 1024.0 * 1024.0


class OskiDbSizeSnapshot(models.Model):
    _name = "oski.db.size.snapshot"
    _description = "Database Size Snapshot"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "date desc"
    _rec_name = "date"

    date = fields.Date(string="Snapshot Date", required=True, index=True,
                       default=fields.Date.context_today)
    db_size_mb = fields.Float(string="Database (MB)", digits=(16, 2))
    attachment_size_mb = fields.Float(string="Attachments (MB)", digits=(16, 2))
    attachment_count = fields.Integer(string="Attachment Files")

    _date_uniq = models.Constraint("UNIQUE(date)", "There is already a snapshot for this day.")

    @api.model
    def _measure(self):
        """Current figures, read-only SQL, no parameter built into a statement."""
        self.env.cr.execute("SELECT pg_database_size(current_database())")
        db_size = self.env.cr.fetchone()[0]
        self.env.cr.execute(
            "SELECT COALESCE(SUM(file_size), 0), COUNT(*) FROM ir_attachment")
        att_size, att_count = self.env.cr.fetchone()
        return {
            "db_size_mb": round(db_size / MB, 2),
            "attachment_size_mb": round(att_size / MB, 2),
            "attachment_count": att_count,
        }

    @api.model
    def _cron_snapshot(self):
        """One snapshot per day (a second run updates it), purge, threshold."""
        today = fields.Date.context_today(self)
        values = self._measure()
        snapshot = self.search([("date", "=", today)], limit=1)
        if snapshot:
            snapshot.write(values)
        else:
            snapshot = self.create(dict(values, date=today))
        self.search([("date", "<", today - timedelta(days=RETENTION_DAYS))]).unlink()
        self._check_threshold(snapshot)
        return snapshot

    @api.model
    def _check_threshold(self, snapshot):
        raw = self.env["ir.config_parameter"].get_param(PARAM_THRESHOLD, "0")
        try:
            threshold = float(raw or 0)
        except ValueError:
            threshold = 0.0
        if threshold <= 0 or snapshot.db_size_mb <= threshold:
            return False
        if self.env["mail.activity"].search_count([("res_model", "=", self._name)]):
            return False
        user = self.env.ref("base.user_admin", raise_if_not_found=False)
        if not user or not user.active:
            user = self.env["res.users"].search(
                [("all_group_ids", "in", self.env.ref("base.group_system").ids)],
                order="id", limit=1)
        if not user:
            return False
        snapshot.activity_schedule(
            "mail.mail_activity_data_todo",
            summary=self.env._("Database size above the threshold"),
            note=self.env._(
                "The database is %(size).2f MB, the alert threshold is %(threshold).2f MB.",
                size=snapshot.db_size_mb, threshold=threshold),
            user_id=user.id,
        )
        return True
