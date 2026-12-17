# -*- coding: utf-8 -*-
{
    "name": "Amount in Words",
    "version": "18.0.1.0.0",
    "category": "Accounting/Accounting",
    "summary": "Print the total amount in words on invoices, with an optional Arabic line.",
    "author": "OdooSkills",
    "website": "https://apps.odooskills.com",
    "support": "apps@odooskills.com",
    "license": "LGPL-3",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01_invoice.png",
        "static/description/screenshot_02_quotation.png",
        "static/description/screenshot_03_purchase.png",
        "static/description/screenshot_04_settings.png",
    ],
    "depends": ["account"],
    "data": ["views/res_config_settings_views.xml", "report/report_invoice.xml"],
    "auto_install": False,
    "installable": True,
    "application": False,
}
