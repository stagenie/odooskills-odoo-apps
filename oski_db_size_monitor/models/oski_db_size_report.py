from odoo import Command, api, fields, models

MB = 1024.0 * 1024.0
TOP_TABLES = 20
TOP_MODELS = 50


class OskiDbSizeReport(models.TransientModel):
    _name = "oski.db.size.report"
    _description = "Database Size Report"
    _transient_max_hours = 1.0

    db_size_mb = fields.Float(string="Database (MB)", digits=(16, 2), readonly=True)
    attachment_size_mb = fields.Float(string="Attachments (MB)", digits=(16, 2), readonly=True)
    attachment_count = fields.Integer(string="Attachment Files", readonly=True)
    attachment_other_count = fields.Integer(string="Files in Other Models", readonly=True)
    attachment_other_mb = fields.Float(string="Other Models (MB)", digits=(16, 2), readonly=True)
    table_ids = fields.One2many("oski.db.size.report.table", "report_id",
                                string="Biggest Tables", readonly=True)
    attachment_ids = fields.One2many("oski.db.size.report.attachment", "report_id",
                                     string="Attachments by Model", readonly=True)

    @api.depends_context("lang")
    def _compute_display_name(self):
        for report in self:
            report.display_name = self.env._("Database Size")

    @api.model
    def _top_tables(self):
        cr = self.env.cr
        cr.execute(
            """
            SELECT c.relname, pg_total_relation_size(c.oid), GREATEST(c.reltuples, 0)::bigint
              FROM pg_class c
              JOIN pg_namespace n ON n.oid = c.relnamespace
             WHERE c.relkind = 'r' AND n.nspname = current_schema()
             ORDER BY 2 DESC, 1
             LIMIT %s
            """,
            (TOP_TABLES,),
        )
        models_by_table = {}
        for model in self.env.registry.values():
            if model._table and not model._abstract:
                models_by_table.setdefault(model._table, model)
        lines = []
        for table, size, rows in cr.fetchall():
            model = models_by_table.get(table)
            lines.append(Command.create({
                "table_name": table,
                "model_name": model._name if model is not None else False,
                "size_mb": round(size / MB, 2),
                "row_estimate": rows,
            }))
        return lines

    @api.model
    def _attachments_by_model(self):
        cr = self.env.cr
        cr.execute(
            """
            SELECT res_model, COUNT(*), COALESCE(SUM(file_size), 0)
              FROM ir_attachment
             GROUP BY res_model
             ORDER BY 3 DESC, 2 DESC
             LIMIT %s
            """,
            (TOP_MODELS,),
        )
        return [Command.create({
            "res_model": res_model or False,
            "attachment_count": count,
            "size_mb": round(size / MB, 2),
        }) for res_model, count, size in cr.fetchall()]

    @api.model
    def action_create_report(self):
        values = self.env["oski.db.size.snapshot"]._measure()
        values["table_ids"] = self._top_tables()
        values["attachment_ids"] = self._attachments_by_model()
        listed = [c[2] for c in values["attachment_ids"]]
        values["attachment_other_count"] = max(
            values["attachment_count"] - sum(v["attachment_count"] for v in listed), 0)
        values["attachment_other_mb"] = round(max(
            values["attachment_size_mb"] - sum(v["size_mb"] for v in listed), 0.0), 2)
        return self.create(values)

    @api.model
    def action_open_report(self):
        report = self.action_create_report()
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Database Size"),
            "res_model": self._name,
            "res_id": report.id,
            "view_mode": "form",
            "target": "current",
        }


class OskiDbSizeReportTable(models.TransientModel):
    _name = "oski.db.size.report.table"
    _description = "Database Size Report Table"
    _transient_max_hours = 1.0
    _order = "size_mb desc, table_name"

    report_id = fields.Many2one("oski.db.size.report", ondelete="cascade", required=True)
    table_name = fields.Char(string="PostgreSQL Table", readonly=True)
    model_name = fields.Char(string="Odoo Model", readonly=True)
    size_mb = fields.Float(string="Total Size (MB)", digits=(16, 2), readonly=True)
    row_estimate = fields.Integer(string="Estimated Rows", readonly=True)


class OskiDbSizeReportAttachment(models.TransientModel):
    _name = "oski.db.size.report.attachment"
    _description = "Database Size Report Attachments"
    _transient_max_hours = 1.0
    _order = "size_mb desc, res_model"

    report_id = fields.Many2one("oski.db.size.report", ondelete="cascade", required=True)
    res_model = fields.Char(string="Attached To Model", readonly=True)
    attachment_count = fields.Integer(string="Files", readonly=True)
    size_mb = fields.Float(string="Files Size (MB)", digits=(16, 2), readonly=True)
