{
    "name": "Mail Debranding",
    "version": "19.0.1.0.0",
    "category": "Discuss",
    "summary": "Remove 'Powered by Odoo' from outgoing emails and the portal footer, per company.",
    "description": """
Removes the "Powered by Odoo" mention from the standard email layouts and
from the portal pages, for each company that keeps the setting on. The company
name, logo, contact details and unfollow link stay in place.
""",
    "author": "OdooSkills",
    "website": "https://apps.odooskills.com",
    "support": "apps@odooskills.com",
    "license": "LGPL-3",
    "depends": ["mail", "portal", "base_setup"],
    "data": [
        "views/res_config_settings_views.xml",
        "views/mail_layouts.xml",
        "views/portal_templates.xml",
    ],
    "installable": True,
    "application": False,
}
