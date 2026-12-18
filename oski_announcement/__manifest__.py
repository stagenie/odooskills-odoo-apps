{
    "name": "Internal Announcements",
    "version": "18.0.1.0.0",
    "category": "Productivity",
    "summary": "Announcement banner at the top of the web client for internal users, closable, with no read tracking.",
    "description": """
Internal announcements
======================

An administrator writes announcements (title, rich text, start, end, target
groups, companies, color). The announcements in progress are shown as banners at
the top of the web client to the targeted internal users. Several announcements
are stacked, the most recent first.

- Each user can close a banner. The choice is kept in the browser only (local storage); editing the announcement shows it again.
- Nothing is recorded in the database about who saw or closed an announcement: there is no read tracking.
- Empty target groups mean all internal users; empty companies mean all companies.
- Portal and public users never get announcements.
- Announcements are managed in Settings > Users & Companies > Announcements (administrators only).
""",
    "author": "OdooSkills",
    "website": "https://apps.odooskills.com",
    "support": "apps@odooskills.com",
    "license": "LGPL-3",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01_banner.png",
        "static/description/screenshot_02_form.png",
    ],
    "depends": ["web", "mail"],
    "data": [
        "security/ir.model.access.csv",
        "views/oski_announcement_views.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "oski_announcement/static/src/banner/*",
        ],
        "web.assets_tests": [
            "oski_announcement/static/tests/tours/**/*",
        ],
    },
    "installable": True,
    "application": False,
}
