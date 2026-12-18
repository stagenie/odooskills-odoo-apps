# -*- coding: utf-8 -*-
{
    "name": "Purchase Weight/Volume",
    "version": "19.0.1.0.0",
    "category": "Inventory/Purchase",
    "summary": "Total weight and volume of every request for quotation and purchase order, on screen and on the PDF.",
    "description": """
Weight and volume of purchase orders
====================================

Shows the total weight and the total volume of a request for quotation or
purchase order, under the totals on screen and on the printed PDF.

- Only physical goods are counted: services, sections and notes are ignored.
- Quantities are converted into the unit of measure of the product, so a
  line bought by the dozen weighs twelve units.
- Totals use the weight and volume unit chosen in the settings
  (kg or lb, m3 or ft3).
- Optional columns in the purchase order lists.
""",
    "author": "OdooSkills",
    "website": "https://apps.odooskills.com",
    "support": "apps@odooskills.com",
    "license": "LGPL-3",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01_rfq.png",
        "static/description/screenshot_02_pdf.png",
    ],
    "depends": ["purchase"],
    "data": [
        "views/purchase_order_views.xml",
        "report/purchase_report_templates.xml",
    ],
    "installable": True,
    "application": False,
}
