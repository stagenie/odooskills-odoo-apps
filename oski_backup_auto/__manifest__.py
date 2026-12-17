# -*- coding: utf-8 -*-
{
    "name": "Automatic Backup",
    "version": "18.0.1.0.0",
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
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01_configuration.png",
        "static/description/screenshot_02_logs.png",
        "static/description/screenshot_03_failed.png",
    ],
    "depends": ["base", "mail"],
    "data": [
        "security/ir.model.access.csv",
        "data/ir_cron.xml",
        "views/oski_backup_views.xml",
    ],
    "installable": True,
    "application": False,
}
