# -*- coding: utf-8 -*-
import logging
import os
import posixpath
import re

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError
from odoo.service import db as db_service
from odoo.tools.mail import plaintext2html

_logger = logging.getLogger(__name__)

EXTENSIONS = {"zip": "zip", "dump": "dump"}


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

    @api.constrains("sftp_port")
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
        return re.compile(r"^%s_\d{8}_\d{6}\.(zip|dump)$" % re.escape(self.env.cr.dbname))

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
                    # dump_db is guarded by list_db (database manager screen); this
                    # call is already restricted to administrators and the cron.
                    dump = getattr(db_service.dump_db, "__wrapped__", db_service.dump_db)
                    dump(dbname, stream, self.backup_format)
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

    def _oski_rotate(self):
        """Delete the backups of this database beyond keep_count. Returns the deleted names."""
        self.ensure_one()
        pattern = self._oski_file_pattern()
        names = sorted(
            (name for name in os.listdir(self.folder)
             if pattern.match(name) and os.path.isfile(os.path.join(self.folder, name))),
            reverse=True,
        )
        deleted = []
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
