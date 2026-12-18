# -*- coding: utf-8 -*-
{
    "name": "Sale Weight and Volume",
    "version": "18.0.1.0.0",
    "category": "Sales",
    "summary": "Total weight and volume of every quotation and sales order, on screen and on the PDF.",
    "description": """
Weight and volume of quotations and sales orders
================================================

Shows the total weight and the total volume of a quotation or sales order,
under the totals on screen and on the printed PDF.

- Only physical goods are counted: services, sections, notes and combo
  parent lines are ignored (the items of a combo are counted).
- Quantities are converted into the unit of measure of the product, so a
  line sold by the dozen weighs twelve units.
- Totals use the weight and volume unit chosen in the settings
  (kg or lb, m3 or ft3).
- Optional columns in the quotations list.
""",
    "author": "OdooSkills",
    "website": "https://apps.odooskills.com",
    "support": "apps@odooskills.com",
    "license": "LGPL-3",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01_quotation.png",
        "static/description/screenshot_02_pdf.png",
    ],
    "depends": ["sale"],
    "data": [
        "views/sale_order_views.xml",
        "report/sale_report_templates.xml",
    ],
    "installable": True,
    "application": False,
}
