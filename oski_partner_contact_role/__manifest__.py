# -*- coding: utf-8 -*-
{
    "name": "Contact Roles",
    "version": "19.0.1.0.0",
    "category": "Sales/CRM",
    "summary": "Tag contacts with roles such as decision maker, billing or delivery, and filter by role.",
    "description": """
Adds a list of roles that can be put on any contact, for example decision
maker, billing, purchasing, technical or delivery. Roles show as coloured tags
on the contact form, on the contact cards of a company, in the contacts list,
and can be used to filter and group contacts. The role list is editable and
translatable; archived roles disappear from the selector but stay on the
contacts that already carry them.
""",
    "author": "OdooSkills",
    "website": "https://apps.odooskills.com",
    "support": "apps@odooskills.com",
    "license": "LGPL-3",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01_form.png",
        "static/description/screenshot_02_contacts.png",
    ],
    "depends": ["contacts"],
    "data": [
        "security/ir.model.access.csv",
        "data/roles.xml",
        "views/oski_partner_role_views.xml",
        "views/res_partner_views.xml",
    ],
    "installable": True,
    "application": False,
}
