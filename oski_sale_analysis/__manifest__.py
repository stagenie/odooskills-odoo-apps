# -*- coding: utf-8 -*-
{
    "name": "Sales Analysis Pack",
    "version": "19.0.1.0.0",
    "category": "Sales/Sales",
    "summary": "Read-only sales analyses: ABC classes, RFM segments, dormant customers, order backlog and quotation conversion.",
    "description": """
Five read-only analyses under Sales > Reporting, computed live by SQL views
on confirmed sales orders: ABC classes of products and customers, RFM
segments, dormant customers, backlog of lines still to deliver or invoice,
and quotation conversion per salesperson and month.
""",
    "author": "OdooSkills",
    "website": "https://apps.odooskills.com",
    "support": "apps@odooskills.com",
    "license": "LGPL-3",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01_abc.png",
        "static/description/screenshot_02_rfm.png",
        "static/description/screenshot_03_dormant.png",
        "static/description/screenshot_04_backlog.png",
        "static/description/screenshot_05_phone.png",
    ],
    "depends": ["sale_management"],
    "data": [
        "security/ir.model.access.csv",
        "security/oski_sale_analysis_security.xml",
        "views/oski_sale_abc_views.xml",
        "views/oski_sale_rfm_views.xml",
        "views/oski_sale_dormant_views.xml",
        "views/oski_sale_backlog_views.xml",
        "views/oski_sale_conversion_views.xml",
        "views/res_config_settings_views.xml",
        "views/menus.xml",
    ],
    "installable": True,
    "application": False,
}
