# -*- coding: utf-8 -*-
{
    "name": "Contact First/Last Name",
    "version": "19.0.1.0.0",
    "category": "Sales/CRM",
    "summary": "First name and last name on individual contacts, with a configurable name order.",
    "description": """
Adds a first name and a last name to individual contacts. The contact name is
composed from them in the order chosen in the settings (First Last, Last First
or Last, First). The contacts of a company and the partners of users created
with a name only are split automatically, also at installation; a standalone
person is managed once its given and family names are typed. Company names are
never touched, and changing the order only rewrites the names still in the
module's format.
""",
    "author": "OdooSkills",
    "website": "https://apps.odooskills.com",
    "support": "apps@odooskills.com",
    "license": "LGPL-3",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01_form.png",
        "static/description/screenshot_02_settings.png",
    ],
    "depends": ["contacts"],
    "data": [
        "views/res_partner_views.xml",
        "views/res_config_settings_views.xml",
    ],
    "post_init_hook": "post_init_hook",
    "installable": True,
    "application": False,
}
