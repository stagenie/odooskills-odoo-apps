# -*- coding: utf-8 -*-
{
    "name": "Company Stamp & Signature",
    "version": "18.0.1.0.0",
    "category": "Accounting/Accounting",
    "summary": "Print your company stamp and signature on invoices, orders and delivery slips.",
    "author": "OdooSkills",
    "website": "https://apps.odooskills.com",
    "support": "apps@odooskills.com",
    "license": "LGPL-3",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01_invoice.png",
        "static/description/screenshot_02_settings.png",
        "static/description/screenshot_03_delivery.png",
        "static/description/screenshot_04_purchase.png",
    ],
    "depends": ["account"],
    "data": [
        "report/stamp_templates.xml",
        "views/res_config_settings_views.xml",
    ],
    "auto_install": False,
    "installable": True,
    "application": False,
}
