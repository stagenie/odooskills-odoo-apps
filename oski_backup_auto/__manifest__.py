# -*- coding: utf-8 -*-
{
    "name": "Automatic Backup",
    "version": "19.0.1.0.0",
    "category": "Administration",
    "summary": "Scheduled database backups to a server folder, with rotation, a log, a failure mail and optional SFTP copy.",
    "description": """
Daily backup of the current database (database + filestore zip, or database
only dump) into a folder of the server. Keeps the N newest backups, logs every
run, mails an alert on failure and can copy each backup to an SFTP server.
Administrators only.
""",
    "author": "OdooSkills",
    "website": "https://apps.odooskills.com",
    "support": "apps@odooskills.com",
    "license": "LGPL-3",
    "depends": ["base", "mail"],
    "data": [
        "security/ir.model.access.csv",
        "data/ir_cron.xml",
        "views/oski_backup_views.xml",
    ],
    "installable": True,
    "application": False,
}
