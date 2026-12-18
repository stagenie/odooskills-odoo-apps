from datetime import timedelta
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import AccessError
from odoo.tests.common import TransactionCase, tagged
from odoo.tools import mute_logger

SNAPSHOT = "oski.db.size.snapshot"
MEASURE = "odoo.addons.oski_db_size_monitor.models.oski_db_size_snapshot.OskiDbSizeSnapshot._measure"


@tagged("post_install", "-at_install", "oski_db_size_monitor")
class TestDbSizeMonitor(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
        cls.Snapshot = cls.env[SNAPSHOT]
        cls.Report = cls.env["oski.db.size.report"]
        cls.Snapshot.search([]).unlink()
        cls.env["ir.config_parameter"].set_param("oski_db_size_monitor.threshold_mb", "0")
        cls.today = fields.Date.context_today(cls.Snapshot)

    def _measure_stub(self, size):
        return {"db_size_mb": size, "attachment_size_mb": 1.5, "attachment_count": 3}

    def _open_activities(self):
        return self.env["mail.activity"].search([("res_model", "=", SNAPSHOT)])

    def test_snapshot_once_per_day(self):
        with patch(MEASURE, return_value=self._measure_stub(100.0)):
            self.Snapshot._cron_snapshot()
        with patch(MEASURE, return_value=self._measure_stub(120.0)):
            self.Snapshot._cron_snapshot()
        rows = self.Snapshot.search([])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows.date, self.today)
        self.assertEqual(rows.db_size_mb, 120.0)
        with self.assertRaises(Exception), self.cr.savepoint(), mute_logger("odoo.sql_db"):
            self.Snapshot.create({"date": self.today})

    def test_real_measure(self):
        self.Snapshot._cron_snapshot()
        row = self.Snapshot.search([])
        self.assertGreater(row.db_size_mb, 0)
        self.assertGreaterEqual(row.attachment_count, 0)

    def test_top_tables_listed(self):
        report = self.Report.action_create_report()
        lines = report.table_ids
        self.assertTrue(0 < len(lines) <= 20)
        sizes = lines.mapped("size_mb")
        self.assertEqual(sizes, sorted(sizes, reverse=True))
        mapped = [line for line in lines if line.model_name]
        self.assertTrue(mapped)
        for line in mapped:
            self.assertEqual(self.env[line.model_name]._table, line.table_name)
        self.assertTrue(lines.filtered(lambda l: l.table_name == "ir_model_data" and l.model_name == "ir.model.data"))
        self.assertGreater(report.db_size_mb, 0)
        self.assertEqual(self.Report._transient_max_hours, 1.0)

    def test_attachment_by_model(self):
        def figures():
            report = self.Report.action_create_report()
            line = report.attachment_ids.filtered(lambda l: l.res_model == "res.partner")
            return len(line) and (line.attachment_count, line.size_mb) or (0, 0.0), report
        (count0, size0), report0 = figures()
        self.env["ir.attachment"].create({
            "name": "big.bin", "res_model": "res.partner", "res_id": 1,
            "raw": b"x" * (2 * 1024 * 1024),
        })
        (count1, size1), report1 = figures()
        self.assertEqual(count1, count0 + 1)
        self.assertAlmostEqual(size1 - size0, 2.0, delta=0.02)
        self.assertGreaterEqual(report1.attachment_count, report0.attachment_count + 1)
        self.assertAlmostEqual(report1.attachment_size_mb - report0.attachment_size_mb, 2.0, delta=0.02)

    def test_threshold_creates_one_activity(self):
        icp = self.env["ir.config_parameter"]
        with patch(MEASURE, return_value=self._measure_stub(500.0)):
            self.Snapshot._cron_snapshot()
            self.assertFalse(self._open_activities(), "threshold 0 means off")
            icp.set_param("oski_db_size_monitor.threshold_mb", "1000")
            self.Snapshot._cron_snapshot()
            self.assertFalse(self._open_activities(), "below threshold")
            icp.set_param("oski_db_size_monitor.threshold_mb", "400")
            self.Snapshot._cron_snapshot()
            self.Snapshot._cron_snapshot()
            activities = self._open_activities()
            self.assertEqual(len(activities), 1)
            self.assertEqual(activities.user_id, self.env.ref("base.user_admin"))
            self.assertEqual(activities.res_id, self.Snapshot.search([]).id)
            self.assertEqual(activities.activity_type_id, self.env.ref("mail.mail_activity_data_todo"))
            # next day, still over, one is still open: no second one
            self.Snapshot.search([]).write({"date": self.today - timedelta(days=1)})
            self.Snapshot._cron_snapshot()
            self.assertEqual(len(self._open_activities()), 1)

    def test_settings_threshold(self):
        self.env["res.config.settings"].create({"oski_db_size_threshold_mb": 750.0}).execute()
        self.assertEqual(
            float(self.env["ir.config_parameter"].get_param("oski_db_size_monitor.threshold_mb")), 750.0)

    def test_non_admin_refused(self):
        user = self.env["res.users"].create({
            "name": "Plain", "login": "oski_dbsize_plain",
            "group_ids": [Command.set([self.env.ref("base.group_user").id])],
        })
        with patch(MEASURE, return_value=self._measure_stub(10.0)):
            self.Snapshot._cron_snapshot()
        with self.assertRaises(AccessError):
            self.Snapshot.with_user(user).search([])
        with self.assertRaises(AccessError):
            self.Snapshot.with_user(user)._cron_snapshot()
        with self.assertRaises(AccessError):
            self.Report.with_user(user).action_create_report()

    def test_report_creator_only(self):
        other = self.env["res.users"].create({
            "name": "Other admin", "login": "oski_dbsize_admin2",
            "group_ids": [Command.set([self.env.ref("base.group_system").id])],
        })
        report = self.Report.action_create_report()
        self.assertTrue(self.Report.search([("id", "=", report.id)]))
        self.assertFalse(self.Report.with_user(other).search([("id", "=", report.id)]))

    def test_old_snapshots_purged(self):
        for days in (400, 366, 365, 1):
            self.Snapshot.create({"date": self.today - timedelta(days=days),
                                  "db_size_mb": 1.0, "attachment_size_mb": 0.0, "attachment_count": 0})
        with patch(MEASURE, return_value=self._measure_stub(5.0)):
            self.Snapshot._cron_snapshot()
        dates = set(self.Snapshot.search([]).mapped("date"))
        self.assertEqual(dates, {self.today - timedelta(days=d) for d in (365, 1, 0)})
