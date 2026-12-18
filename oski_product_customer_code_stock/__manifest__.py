# -*- coding: utf-8 -*-
{
    "name": "Customer Codes - Stock",
    "version": "19.0.1.0.0",
    "category": "Sales",
    "summary": "Print the customer's product code on the delivery slip and on the picking operations PDF.",
    "description": """
Customer codes on delivery documents
====================================

Bridge between Customer Product Codes and Inventory. It adds a "Customer
Ref." column to the delivery slip (before and after validation, grouped
lines included) and to the picking operations PDF, taken from the sale order
line of each move. Nothing to configure.
""",
    "author": "OdooSkills",
    "website": "https://apps.odooskills.com",
    "support": "apps@odooskills.com",
    "license": "LGPL-3",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01_slip.png",
    ],
    "depends": ["oski_product_customer_code", "sale_stock"],
    "data": [
        "report/stock_report_templates.xml",
    ],
    "auto_install": True,
    "installable": True,
    "application": False,
}
