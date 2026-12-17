# -*- coding: utf-8 -*-
{
    "name": "Valued Delivery Slip",
    "version": "19.0.1.0.0",
    "category": "Inventory/Inventory",
    "summary": "Print unit prices, discounts and totals on delivery slips, per customer or company-wide.",
    "author": "OdooSkills",
    "website": "https://apps.odooskills.com",
    "support": "apps@odooskills.com",
    "license": "LGPL-3",
    "depends": ["sale_stock"],
    "data": [
        "views/res_partner_views.xml",
        "views/res_config_settings_views.xml",
        "report/report_deliveryslip.xml",
    ],
    "installable": True,
    "application": False,
}
