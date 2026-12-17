# -*- coding: utf-8 -*-
{
    "name": "Partner Documents",
    "version": "19.0.1.0.0",
    "category": "Sales/CRM",
    "summary": "Keep the documents of each contact (registration, insurance, licenses) with expiry dates and reminder activities.",
    "description": """
Documents per contact: type, number, issue and expiry dates, attached files and
a computed state (valid, expiring soon, expired). A daily scheduled action
plans one reminder activity for the responsible user before the expiry date.
""",
    "author": "OdooSkills",
    "website": "https://apps.odooskills.com",
    "support": "apps@odooskills.com",
    "license": "LGPL-3",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01_documents.png",
        "static/description/screenshot_02_document.png",
        "static/description/screenshot_03_contact.png",
    ],
    "depends": ["contacts", "mail"],
    "data": [
        "security/oski_partner_document_security.xml",
        "security/ir.model.access.csv",
        "data/oski_partner_document_data.xml",
        "views/oski_partner_document_views.xml",
    ],
    "installable": True,
    "application": False,
}
