# -*- coding: utf-8 -*-
import builtins
import os
import shutil
import stat
import tempfile
from unittest.mock import patch

from odoo.exceptions import AccessError, ValidationError
from odoo.tests.common import TransactionCase, new_test_user, tagged
from odoo.tools import mute_logger

LOGGER = "odoo.addons.oski_backup_auto.models.oski_backup_config"


@tagged("post_install", "-at_install")
class TestOskiBackup(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
        cls.dbname = cls.env.cr.dbname

    def setUp(self):
        super().setUp()
        self.folder = tempfile.mkdtemp(prefix="oski_backup_test_")
        self.addCleanup(self._remove_folder, self.folder)

    @staticmethod
    def _remove_folder(path):
        if os.path.isdir(path):
            os.chmod(path, stat.S_IRWXU)
            shutil.rmtree(path, ignore_errors=True)

    def _config(self, **vals):
        values = {
            "name": "Test backup",
            "folder": self.folder,
            "backup_format": "dump",
            "notify_email": "backup-alerts@example.com",
        }
        values.update(vals)
        return self.env["oski.backup.config"].create(values)

    def _touch(self, name):
        path = os.path.join(self.folder, name)
        with open(path, "wb") as fh:
            fh.write(b"x")
        return path

    def test_dump_written_and_logged(self):
        config = self._config()
        log = config._oski_run_backup()
        self.assertEqual(log.state, "done", log.message)
        self.assertEqual(log.sftp_state, "none")
        self.assertRegex(log.filename, r"^%s_\d{8}_\d{6}\.dump$" % self.dbname)
        path = os.path.join(self.folder, log.filename)
        self.assertTrue(os.path.isfile(path))
        self.assertGreater(os.path.getsize(path), 0)
        self.assertEqual(log.size, os.path.getsize(path))
        self.assertFalse([f for f in os.listdir(self.folder) if f.endswith(".part")])
        # The backup file is readable by its owner only.
        self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600)

    def test_rotation_keeps_n(self):
        for day in range(1, 10):
            self._touch("%s_202601%02d_000000.dump" % (self.dbname, day))
        config = self._config(keep_count=7)
        config._oski_rotate()
        left = sorted(os.listdir(self.folder))
        self.assertEqual(len(left), 7)
        # The two oldest ones are gone.
        self.assertNotIn("%s_20260101_000000.dump" % self.dbname, left)
        self.assertNotIn("%s_20260102_000000.dump" % self.dbname, left)
        self.assertIn("%s_20260109_000000.dump" % self.dbname, left)

    def test_rotation_only_own_files(self):
        for day in range(1, 10):
            self._touch("%s_202601%02d_000000.zip" % (self.dbname, day))
        foreign = [
            "other.zip",
            "otherdb_20260101_000000.zip",
            "%s_20250101_000000.zip.part" % self.dbname,
            "%s_2025_backup.zip" % self.dbname,
            "x%s_20250101_000000.zip" % self.dbname,
        ]
        for name in foreign:
            self._touch(name)
        config = self._config(keep_count=1)
        config._oski_rotate()
        left = set(os.listdir(self.folder))
        self.assertEqual(left, set(foreign) | {"%s_20260109_000000.zip" % self.dbname})

    @mute_logger(LOGGER)
    def test_unwritable_folder(self):
        if os.geteuid() == 0:
            self.skipTest("root can write in a read-only folder")
        config = self._config()
        os.chmod(self.folder, 0o500)
        mails_before = self.env["mail.mail"].sudo().search([])
        log = config._oski_run_backup()
        os.chmod(self.folder, stat.S_IRWXU)
        self.assertEqual(log.state, "failed")
        self.assertTrue(log.message)
        self.assertEqual(os.listdir(self.folder), [])
        mail = self.env["mail.mail"].sudo().search([]) - mails_before
        self.assertEqual(len(mail), 1)
        self.assertEqual(mail.email_to, "backup-alerts@example.com")
        self.assertIn("failed", mail.subject.lower())

    def test_relative_folder_refused(self):
        with self.assertRaises(ValidationError):
            self._config(folder="backups/odoo")
        with self.assertRaises(ValidationError):
            self._config(folder="/var/backups/../../etc")
        with self.assertRaises(ValidationError):
            self._config(keep_count=0)

    def test_sftp_without_paramiko(self):
        config = self._config(
            sftp_enabled=True,
            sftp_host="sftp.example.com",
            sftp_user="backup",
            sftp_password="s3cret-pass",
            sftp_path="/backups",
        )
        real_import = builtins.__import__

        def fake_import(name, *args, **kwargs):
            if name == "paramiko" or name.startswith("paramiko."):
                raise ImportError("No module named 'paramiko'")
            return real_import(name, *args, **kwargs)

        with patch("builtins.__import__", side_effect=fake_import):
            log = config._oski_run_backup()
        self.assertEqual(log.state, "done", log.message)
        self.assertEqual(log.sftp_state, "failed")
        self.assertIn("paramiko is not installed", log.message)
        self.assertNotIn("s3cret-pass", log.message)
        self.assertTrue(os.path.isfile(os.path.join(self.folder, log.filename)))

    @mute_logger(LOGGER)
    def test_password_never_in_messages(self):
        if os.geteuid() == 0:
            self.skipTest("root can write in a read-only folder")
        config = self._config(
            folder=os.path.join(self.folder, "missing", "s3cret-pass"),
            sftp_enabled=True,
            sftp_host="sftp.example.com",
            sftp_password="s3cret-pass",
        )
        os.chmod(self.folder, 0o500)
        mails_before = self.env["mail.mail"].sudo().search([])
        log = config._oski_run_backup()
        os.chmod(self.folder, stat.S_IRWXU)
        mail = self.env["mail.mail"].sudo().search([]) - mails_before
        self.assertEqual(log.state, "failed")
        self.assertNotIn("s3cret-pass", log.message)
        self.assertNotIn("s3cret-pass", mail.body_html or "")
        self.assertNotIn("s3cret-pass", mail.subject or "")

    @mute_logger(LOGGER)
    def test_failure_mail_falls_back_to_company(self):
        if os.geteuid() == 0:
            self.skipTest("root can write in a read-only folder")
        self.env.company.email = "company@example.com"
        config = self._config(notify_email=False)
        os.chmod(self.folder, 0o500)
        mails_before = self.env["mail.mail"].sudo().search([])
        config._oski_run_backup()
        os.chmod(self.folder, stat.S_IRWXU)
        mail = self.env["mail.mail"].sudo().search([]) - mails_before
        self.assertEqual(mail.email_to, "company@example.com")

    def test_cron_follows_active_configs(self):
        cron = self.env.ref("oski_backup_auto.oski_ir_cron_backup")
        self.env["oski.backup.config"].search([]).active = False
        self.assertFalse(cron.active)
        config = self._config()
        self.assertTrue(cron.active)
        config.active = False
        self.assertFalse(cron.active)
        config.active = True
        self.assertTrue(cron.active)
        config.unlink()
        self.assertFalse(cron.active)

    def test_non_admin_no_access(self):
        self._config()
        # Internal user without the Settings right (a sales user, when sale is installed).
        groups = "base.group_user"
        if self.env.ref("sales_team.group_sale_salesman", raise_if_not_found=False):
            groups = "sales_team.group_sale_salesman"
        user = new_test_user(self.env, login="oski_backup_sales", groups=groups)
        with self.assertRaises(AccessError):
            self.env["oski.backup.config"].with_user(user).search([])
        with self.assertRaises(AccessError):
            self.env["oski.backup.log"].with_user(user).search([])
        with self.assertRaises(AccessError):
            self.env["oski.backup.config"].with_user(user).create({"name": "x", "folder": "/tmp"})
