# -*- coding: utf-8 -*-
import json
import logging
import os
import posixpath
import re
import shutil
import subprocess
import tempfile
import time
import zipfile

import odoo.release
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools import config as odoo_config
from odoo.tools.mail import plaintext2html
from odoo.tools.misc import exec_pg_environ, find_pg_tool

_logger = logging.getLogger(__name__)

EXTENSIONS = {"zip": "zip", "dump": "dump"}
CHUNK = 1024 * 1024
STDERR_MAX = 2000
STALE_PART_SECONDS = 24 * 3600


class PgDumpError(Exception):
    """pg_dump exited with a nonzero code."""


def _has_parent_reference(path):
    return ".." in re.split(r"[\\/]+", path or "")


class OskiBackupConfig(models.Model):
    _name = "oski.backup.config"
    _description = "Backup Configuration"
    _order = "name, id"

    name = fields.Char(required=True)
    active = fields.Boolean(default=True)
    folder = fields.Char(
        required=True,
        help="Absolute path of a folder on the Odoo server, writable by the Odoo process user. "
             "Created if it does not exist.",
    )
    keep_count = fields.Integer(
        string="Backups to keep", default=7, required=True,
        help="Number of newest backups of this database kept in the folder; older ones are deleted.",
    )
    backup_format = fields.Selection(
        [("zip", "Database + files (zip)"), ("dump", "Database only (dump)")],
        string="Format", default="zip", required=True,
    )
    sftp_enabled = fields.Boolean(string="Copy to SFTP")
    sftp_host = fields.Char(string="SFTP host")
    sftp_port = fields.Integer(string="SFTP port", default=22)
    sftp_user = fields.Char(string="SFTP user")
    sftp_password = fields.Char(string="SFTP password", groups="base.group_system", copy=False)
    sftp_path = fields.Char(string="SFTP folder", help="Remote folder; empty means the login folder.")
    sftp_trust_host = fields.Boolean(
        string="Trust unknown host key",
        help="Unticked (recommended): the SFTP server key must already be in the known_hosts file of "
             "the Odoo process user, otherwise the copy is refused. Ticked: any server key is accepted, "
             "which exposes the copy and the password to a man-in-the-middle attack.",
    )
    notify_email = fields.Char(
        string="Alert email",
        help="Recipient of the failure mail. Empty: the company email.",
    )
    log_ids = fields.One2many("oski.backup.log", "config_id", string="Logs")

    # ------------------------------------------------------------------
    # Constraints
    # ------------------------------------------------------------------
    @api.constrains("folder")
    def _check_folder(self):
        for config in self:
            folder = config.folder or ""
            if not os.path.isabs(folder):
                raise ValidationError(_("The backup folder must be an absolute path, for example /var/backups/odoo."))
            if _has_parent_reference(folder):
                raise ValidationError(_("The backup folder must not contain '..'."))

    @api.constrains("folder", "backup_format", "active")
    def _check_folder_unique(self):
        """Two active configurations writing the same format into the same
        folder would rotate each other's backups."""
        actives = self.search([("active", "=", True)])
        for config in self.filtered("active"):
            real = os.path.realpath(config.folder or "")
            for other in actives - config:
                if (other.backup_format == config.backup_format
                        and os.path.realpath(other.folder or "") == real):
                    raise ValidationError(_(
                        "The active configuration %(other)s already writes %(format)s backups "
                        "into this folder. Use another folder or another format.",
                        other=other.name, format=config.backup_format))

    @api.constrains("sftp_path")
    def _check_sftp_path(self):
        for config in self:
            if config.sftp_path and _has_parent_reference(config.sftp_path):
                raise ValidationError(_("The SFTP folder must not contain '..'."))

    @api.constrains("keep_count")
    def _check_keep_count(self):
        for config in self:
            if config.keep_count < 1:
                raise ValidationError(_("At least one backup must be kept."))

    @api.constrains("sftp_port", "sftp_enabled")
    def _check_sftp_port(self):
        for config in self:
            if config.sftp_enabled and not 0 < config.sftp_port < 65536:
                raise ValidationError(_("The SFTP port must be between 1 and 65535."))

    # ------------------------------------------------------------------
    # Cron follows the active configurations
    # ------------------------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        configs = super().create(vals_list)
        self._oski_sync_cron()
        return configs

    def write(self, vals):
        res = super().write(vals)
        if "active" in vals:
            self._oski_sync_cron()
        return res

    def unlink(self):
        res = super().unlink()
        self._oski_sync_cron()
        return res

    @api.model
    def _oski_sync_cron(self):
        cron = self.env.ref("oski_backup_auto.oski_ir_cron_backup", raise_if_not_found=False)
        if not cron:
            return
        wanted = bool(self.sudo().search_count([("active", "=", True)]))
        if cron.sudo().active != wanted:
            cron.sudo().active = wanted

    @api.model
    def _oski_cron_backup(self):
        for config in self.search([("active", "=", True)]):
            config._oski_run_backup()

    # ------------------------------------------------------------------
    # Backup
    # ------------------------------------------------------------------
    def action_backup_now(self):
        self.ensure_one()
        log = self._oski_run_backup()
        return {
            "type": "ir.actions.act_window",
            "res_model": "oski.backup.log",
            "res_id": log.id,
            "view_mode": "form",
            "target": "current",
        }

    def _oski_file_pattern(self):
        """Backups of this database in this configuration's format only: a zip
        configuration never rotates the dumps of another one, and the reverse."""
        return re.compile(r"^%s_\d{8}_\d{6}\.%s$" % (
            re.escape(self.env.cr.dbname), re.escape(EXTENSIONS[self.backup_format])))

    def _oski_redact(self, text):
        """Remove the SFTP password from any text stored or mailed."""
        text = str(text or "")
        password = self.sudo().sftp_password
        if password:
            text = text.replace(password, "***")
        return text

    def _oski_run_backup(self):
        """Back up the current database into the folder. Never raises: returns the log."""
        self.ensure_one()
        dbname = self.env.cr.dbname
        stamp = fields.Datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = "%s_%s.%s" % (dbname, stamp, EXTENSIONS[self.backup_format])
        folder = self.folder
        target = os.path.join(folder, filename)
        part = target + ".part"
        log_vals = {"config_id": self.id, "filename": filename, "sftp_state": "none"}
        messages = []
        try:
            os.makedirs(folder, mode=0o700, exist_ok=True)
            fd = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            try:
                with os.fdopen(fd, "wb") as stream:
                    if self.backup_format == "zip":
                        self._oski_write_zip(stream, part)
                    else:
                        self._oski_write_dump(stream, part)
                size = os.path.getsize(part)
                if not size:
                    raise OSError(_("The dump is empty (pg_dump failed?)."))
                os.replace(part, target)
            except BaseException:
                if os.path.exists(part):
                    os.remove(part)
                raise
        except Exception as exc:  # noqa: BLE001 - every failure is logged and mailed
            message = _("Backup failed: %(error)s", error=self._oski_redact(exc))
            _logger.error("oski_backup_auto: backup of %s failed for configuration %s", dbname, self.id)
            log = self.env["oski.backup.log"].create(dict(log_vals, state="failed", size=0, message=message))
            self._oski_send_failure_mail(log)
            return log

        log_vals.update(state="done", size=size)
        messages.append(_("Backup written: %(path)s", path=target))
        try:
            deleted = self._oski_rotate()
            if deleted:
                messages.append(_("Old backups deleted: %(files)s", files=", ".join(deleted)))
        except Exception as exc:  # noqa: BLE001
            messages.append(_("Rotation failed: %(error)s", error=self._oski_redact(exc)))

        if self.sftp_enabled:
            sftp_ok, sftp_message = self._oski_sftp_send(target, filename)
            log_vals["sftp_state"] = "done" if sftp_ok else "failed"
            messages.append(self._oski_redact(sftp_message))
        log_vals["message"] = "\n".join(str(m) for m in messages)
        log = self.env["oski.backup.log"].create(log_vals)
        if log.sftp_state == "failed":
            self._oski_send_failure_mail(log)
        return log

    # ------------------------------------------------------------------
    # Dump writers (pg_dump with list arguments, never a shell)
    # ------------------------------------------------------------------
    def _oski_pg_dump_command(self, backup_format, part_path=None):
        """pg_dump command line. ``dump``: custom format written to part_path;
        ``zip``: plain SQL on stdout."""
        cmd = [find_pg_tool("pg_dump"), "--no-owner"]
        if backup_format == "dump":
            cmd += ["--format=c", "--file", part_path]
        else:
            cmd += ["--format=p"]
        return cmd + [self.env.cr.dbname]

    def _oski_pg_error(self, returncode, stderr):
        text = (stderr or b"").decode("utf-8", "replace").strip()
        if len(text) > STDERR_MAX:
            text = text[:STDERR_MAX] + "..."
        return PgDumpError(_("pg_dump exited with code %(code)s: %(stderr)s", code=returncode, stderr=text))

    def _oski_write_dump(self, stream, part_path):
        """Custom-format dump; pg_dump writes the .part file itself."""
        result = subprocess.run(
            self._oski_pg_dump_command("dump", part_path),
            env=exec_pg_environ(), stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
        )
        if result.returncode != 0:
            raise self._oski_pg_error(result.returncode, result.stderr)

    def _oski_backup_manifest(self):
        """Same keys as the core database manager manifest.json."""
        cr = self.env.cr
        server_version = cr.connection.server_version
        cr.execute("SELECT name, latest_version FROM ir_module_module WHERE state = 'installed'")
        return {
            "odoo_dump": "1",
            "db_name": cr.dbname,
            "version": odoo.release.version,
            "version_info": odoo.release.version_info,
            "major_version": odoo.release.major_version,
            "pg_version": "%d.%d" % divmod(server_version / 100, 100),
            "modules": dict(cr.fetchall()),
        }

    def _oski_write_zip(self, stream, part_path):
        """Zip readable by the database manager restore: dump.sql (plain SQL),
        manifest.json, filestore/. Everything streamed, nothing held in memory."""
        dbname = self.env.cr.dbname
        with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED, allowZip64=True) as zf:
            with tempfile.TemporaryFile() as stderr:
                proc = subprocess.Popen(
                    self._oski_pg_dump_command("zip"),
                    env=exec_pg_environ(), stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE, stderr=stderr,
                )
                try:
                    with zf.open("dump.sql", "w", force_zip64=True) as entry:
                        shutil.copyfileobj(proc.stdout, entry, CHUNK)
                finally:
                    proc.stdout.close()
                    returncode = proc.wait()
                if returncode != 0:
                    stderr.seek(0)
                    raise self._oski_pg_error(returncode, stderr.read(STDERR_MAX * 2))
            zf.writestr("manifest.json", json.dumps(self._oski_backup_manifest(), indent=4))
            filestore = odoo_config.filestore(dbname)
            if os.path.isdir(filestore):
                for dirpath, dirnames, filenames in os.walk(filestore):
                    dirnames[:] = sorted(d for d in dirnames if not os.path.islink(os.path.join(dirpath, d)))
                    for fname in sorted(filenames):
                        fpath = os.path.join(dirpath, fname)
                        if os.path.islink(fpath) or not os.path.isfile(fpath):
                            continue
                        arcname = posixpath.join(
                            "filestore", *os.path.relpath(fpath, filestore).split(os.sep))
                        zf.write(fpath, arcname)

    # ------------------------------------------------------------------
    # Rotation
    # ------------------------------------------------------------------
    def _oski_rotate(self):
        """Delete the backups of this database in this configuration's format
        beyond keep_count, and the matching .part files older than 24 h.
        Returns the deleted names."""
        self.ensure_one()
        pattern = self._oski_file_pattern()
        part_pattern = re.compile(pattern.pattern[:-1] + r"\.part$")
        deleted = []
        limit = time.time() - STALE_PART_SECONDS
        for name in os.listdir(self.folder):
            path = os.path.join(self.folder, name)
            if (part_pattern.match(name) and os.path.isfile(path) and not os.path.islink(path)
                    and os.path.getmtime(path) < limit):
                os.remove(path)
                deleted.append(name)
        names = sorted(
            (name for name in os.listdir(self.folder)
             if pattern.match(name) and os.path.isfile(os.path.join(self.folder, name))),
            reverse=True,
        )
        for name in names[self.keep_count:]:
            os.remove(os.path.join(self.folder, name))
            deleted.append(name)
        return deleted

    def _oski_sftp_send(self, local_path, filename):
        """Copy the backup to the SFTP server. Returns (ok, message)."""
        self.ensure_one()
        try:
            import paramiko  # noqa: PLC0415 - optional dependency
        except ImportError:
            return False, _("SFTP copy failed: paramiko is not installed on the server.")
        config = self.sudo()
        client = paramiko.SSHClient()
        try:
            client.load_system_host_keys()
            if config.sftp_trust_host:
                client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            else:
                client.set_missing_host_key_policy(paramiko.RejectPolicy())
            client.connect(
                hostname=config.sftp_host,
                port=config.sftp_port or 22,
                username=config.sftp_user or None,
                password=config.sftp_password or None,
                timeout=30,
                allow_agent=False,
                look_for_keys=False,
            )
            sftp = client.open_sftp()
            try:
                remote = posixpath.join(config.sftp_path, filename) if config.sftp_path else filename
                sftp.put(local_path, remote + ".part")
                sftp.posix_rename(remote + ".part", remote)
            finally:
                sftp.close()
        except Exception as exc:  # noqa: BLE001
            return False, _("SFTP copy failed: %(error)s", error=self._oski_redact(exc))
        finally:
            client.close()
        return True, _("SFTP copy done: %(host)s", host=config.sftp_host)

    def _oski_send_failure_mail(self, log):
        self.ensure_one()
        recipient = self.notify_email or self.env.company.email or self.env.ref("base.user_admin").email
        if not recipient:
            _logger.warning("oski_backup_auto: no recipient for the failure mail of configuration %s", self.id)
            return self.env["mail.mail"]
        db = self.env.cr.dbname
        body = _(
            "The automatic backup of the database %(db)s failed.\n\n"
            "Configuration: %(config)s\nFolder: %(folder)s\nFile: %(file)s\n\n%(message)s",
            db=db, config=self.name, folder=self.folder, file=log.filename or "", message=log.message or "",
        )
        return self.env["mail.mail"].sudo().create({
            "subject": _("[%(db)s] Backup failed", db=db),
            "email_to": recipient,
            "email_from": self.env.company.email or self.env.ref("base.user_admin").email or recipient,
            "body_html": plaintext2html(self._oski_redact(body)),
            "auto_delete": False,
        })
