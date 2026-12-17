# -*- coding: utf-8 -*-
{
    "name": "Partner Code Sequence",
    "version": "18.0.1.0.0",
    "category": "Sales/CRM",
    "summary": "Automatic partner code on the Reference field, with a duplicate filter and a mass assign action.",
    "description": """
Gives every new company or standalone contact an automatic code (C00001, ...)
in the standard Reference field. Codes typed by hand are kept, contacts of a
company get no code, copies get a new code, and a filter finds duplicate codes.
""",
    "author": "OdooSkills",
    "website": "https://apps.odooskills.com",
    "support": "apps@odooskills.com",
    "license": "LGPL-3",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01_contacts.png",
        "static/description/screenshot_02_duplicates.png",
        "static/description/screenshot_03_sequence.png",
    ],
    "depends": ["contacts"],
    "data": [
        "data/ir_sequence.xml",
        "data/ir_actions_server.xml",
        "views/res_partner_views.xml",
    ],
    "installable": True,
    "application": False,
}
