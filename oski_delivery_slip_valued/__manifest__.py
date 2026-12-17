# -*- coding: utf-8 -*-
{
    "name": "Valued Delivery Slip",
    "version": "18.0.1.0.0",
    "category": "Inventory/Inventory",
    "summary": "Print unit prices, discounts and totals on delivery slips, per customer or company-wide.",
    "author": "OdooSkills",
    "website": "https://apps.odooskills.com",
    "support": "apps@odooskills.com",
    "license": "LGPL-3",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01_slip.png",
        "static/description/screenshot_02_customer.png",
        "static/description/screenshot_03_settings.png",
    ],
    "depends": ["sale_stock"],
    "data": [
        "views/res_partner_views.xml",
        "views/res_config_settings_views.xml",
        "report/report_deliveryslip.xml",
    ],
    "installable": True,
    "application": False,
}
