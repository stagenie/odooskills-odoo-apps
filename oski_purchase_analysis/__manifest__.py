# -*- coding: utf-8 -*-
{
    "name": "Purchase Analysis Pack",
    "version": "18.0.1.0.0",
    "category": "Inventory/Purchase",
    "summary": "Read-only purchase analyses: ABC classes, price variance, vendor lateness, "
               "three-way backlog and vendor dependency.",
    "description": """
Five read-only analyses under Purchase > Reporting, computed live by SQL views
on confirmed purchase orders, receipts and posted vendor bills: ABC classes of
vendors and products, unit price variance per product, vendor lateness per
receipt, three-way backlog (to receive, received not billed, billed not
received) and vendor dependency per product category.
""",
    "author": "OdooSkills",
    "website": "https://apps.odooskills.com",
    "support": "apps@odooskills.com",
    "license": "LGPL-3",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01_abc.png",
        "static/description/screenshot_02_price_variance.png",
        "static/description/screenshot_03_lateness.png",
        "static/description/screenshot_04_backlog.png",
        "static/description/screenshot_05_dependency.png",
    ],
    "depends": ["purchase_stock"],
    "data": [
        "security/ir.model.access.csv",
        "security/oski_purchase_analysis_security.xml",
        "views/oski_purchase_abc_views.xml",
        "views/oski_purchase_price_variance_views.xml",
        "views/oski_purchase_lateness_views.xml",
        "views/oski_purchase_backlog_views.xml",
        "views/oski_purchase_dependency_views.xml",
        "views/res_config_settings_views.xml",
        "views/menus.xml",
    ],
    "installable": True,
    "application": False,
}
