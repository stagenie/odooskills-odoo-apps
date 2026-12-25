# OdooSkills - Automatic Backup

## Description

Scheduled backups of the current database into a folder of the Odoo server,
with rotation, a log of every run, an alert mail on failure and an optional
copy to an SFTP server. Administrators only.

## Features

- Backup configurations in *Settings > Technical > Backups* (developer mode,
  Settings administrators only).
- Two formats: **Database + files (zip)** (same layout as the database
  manager backup: `dump.sql`, `manifest.json`, `filestore/`) or **Database
  only (dump)** (PostgreSQL custom format, `pg_restore`). The module runs
  `pg_dump` itself and checks its exit code: a failed or interrupted dump is
  logged as failed, never kept as a backup.
- Works whatever the `list_db` setting, because it does not use the web
  database manager.
- File name `<database>_<YYYYMMDD_HHMMSS>.<zip|dump>` (UTC time). The file is
  first written as `.part`, then renamed; a failed run leaves no partial file.
  Backup files are created with mode `600`.
- Rotation, per configuration and per format: only the `keep_count` newest
  files named `<database>_<YYYYMMDD_HHMMSS>.<ext>` (`<ext>` = `zip` or `dump`,
  the format of the configuration) are kept; leftover `.<ext>.part` files of
  this database older than 24 hours (interrupted runs) are removed. No other
  file of the folder is ever deleted: a zip configuration never touches the
  dumps, and the reverse.
- Two active configurations cannot use the same folder (resolved with
  `realpath`) with the same format.
- Log of every run: date, state, file, size, SFTP state, message.
- Failure mail (plain text) to the alert email, otherwise the company email.
- Optional SFTP copy (requires the `paramiko` Python library). Unknown server
  keys are refused unless *Trust unknown host key* is ticked.
- Daily scheduled action, active as soon as one configuration is active,
  inactive when none is. Its settings (time, interval) survive module updates. *Back up now* button on each configuration.

## Configuration

1. Create a folder on the server writable by the Odoo process user, for
   example `/var/backups/odoo`, ideally on another disk.
2. Developer mode, *Settings > Technical > Backups > Configurations*, create a
   configuration: absolute folder path, format, number of backups to keep,
   alert email.
3. Optional SFTP: `pip install paramiko` in the Odoo environment, add the
   server key to the `known_hosts` of the Odoo process user
   (`ssh-keyscan host >> ~/.ssh/known_hosts`), fill in host, port, user,
   password and remote folder.
4. Click *Back up now* once and read the log.

## Limits

- **Not for Odoo Online or Odoo.sh**: the module writes to the server disk and
  runs `pg_dump`; it needs an on-premise or VPS installation.
- **No restore**: restore a zip with the database manager (`/web/database/manager`)
  or `odoo-bin db load`, a dump with `pg_restore`.
- The zip is streamed straight into the backup folder (no temporary copy of
  the filestore); plan free space for the backups kept.
- SFTP: password authentication only; the upload is renamed with the OpenSSH
  `posix-rename` extension (OpenSSH servers); no rotation on the SFTP server
  (manage it on the server side).
- The scheduled action runs inside an Odoo worker: very large databases may
  exceed `limit_time_real_cron`; raise it or use the dump format.
- One database: the module backs up the database it is installed in.

## Compatibility

Tested on Odoo 18.0, Community edition.

## License

LGPL-3.
