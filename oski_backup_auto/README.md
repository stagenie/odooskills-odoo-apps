# OdooSkills - Automatic Backup

## Description

Scheduled backups of the current database into a folder of the Odoo server,
with rotation, a log of every run, an alert mail on failure and an optional
copy to an SFTP server. Administrators only.

## Features

- Backup configurations in *Settings > Technical > Backups* (developer mode,
  Settings administrators only).
- Two formats: **Database + files (zip)** (same content as the database
  manager backup, filestore included) or **Database only (dump)**
  (PostgreSQL custom format, `pg_restore`).
- File name `<database>_<YYYYMMDD_HHMMSS>.<zip|dump>` (UTC time). The file is
  first written as `.part`, then renamed; a failed run leaves no partial file.
  Backup files are created with mode `600`.
- Rotation: only the `keep_count` newest files named
  `<database>_<YYYYMMDD_HHMMSS>.zip|dump` are kept. No other file of the folder
  is ever deleted.
- Log of every run: date, state, file, size, SFTP state, message.
- Failure mail (plain text) to the alert email, otherwise the company email.
- Optional SFTP copy (requires the `paramiko` Python library). Unknown server
  keys are refused unless *Trust unknown host key* is ticked.
- Daily scheduled action, active as soon as one configuration is active,
  inactive when none is. *Back up now* button on each configuration.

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
- The backup is taken by the Odoo process: the zip format copies the filestore
  to a temporary folder first, so plan free disk space of about twice the
  filestore size.
- The module runs the core dump function even when `list_db = False` (the
  database manager screen stays disabled); access is restricted to Settings
  administrators and the scheduled action.
- SFTP: password authentication only; no rotation on the SFTP server (manage
  it on the server side).
- The scheduled action runs inside an Odoo worker: very large databases may
  exceed `limit_time_real_cron`; raise it or use the dump format.
- One database: the module backs up the database it is installed in.

## Compatibility

Odoo 19.0 (Community and Enterprise).

## License

LGPL-3.
