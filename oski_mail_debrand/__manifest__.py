{
    "name": "Mail Debranding",
    "version": "19.0.1.0.0",
    "category": "Discuss",
    "summary": "Remove 'Powered by Odoo' from outgoing emails and the portal and website footer, per company.",
    "description": """
Removes the "Powered by Odoo" mention from the standard email layouts and
from the portal and website pages, for each company that keeps the setting on. The company
name, logo, contact details and unfollow link stay in place.
""",
    "author": "OdooSkills",
    "website": "https://apps.odooskills.com",
    "support": "apps@odooskills.com",
    "license": "LGPL-3",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01_email_debranded.png",
        "static/description/screenshot_02_email_standard.png",
        "static/description/screenshot_03_settings.png",
    ],
    "depends": ["mail", "portal", "base_setup"],
    "data": [
        "views/res_config_settings_views.xml",
        "views/mail_layouts.xml",
        "views/portal_templates.xml",
    ],
    "installable": True,
    "application": False,
}
