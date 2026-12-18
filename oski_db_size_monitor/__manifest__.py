{
    "name": "Database Size Monitor",
    "version": "18.0.1.0.0",
    "category": "Technical",
    "summary": "PostgreSQL size, attachments and biggest tables, a daily history and an alert threshold.",
    "description": """
Database Size Monitor
=====================

An administrators-only screen (Settings > Database Size) with the
size of the PostgreSQL database, the size of the attachments, the 20 biggest
tables and the attachments per model.

- A daily scheduled action keeps one snapshot per day (a second run on the same day updates it) for a year, shown as a graph.
- An alert threshold in MB (Settings > General Settings) creates one activity for the administrator when the database goes above it.
- Read-only: the module only reads sizes, it never deletes or cleans anything.
""",
    "author": "OdooSkills",
    "website": "https://apps.odooskills.com",
    "support": "apps@odooskills.com",
    "license": "LGPL-3",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01_size.png",
        "static/description/screenshot_02_history.png",
        "static/description/screenshot_03_attachments.png",
    ],
    "depends": ["base", "base_setup", "mail"],
    "data": [
        "security/ir.model.access.csv",
        "security/oski_db_size_security.xml",
        "views/oski_db_size_views.xml",
        "views/res_config_settings_views.xml",
        "data/ir_cron.xml",
    ],
    "installable": True,
    "application": False,
}
