# -*- coding: utf-8 -*-
{
    "name": "Purchase Line Numbers",
    "version": "19.0.1.0.0",
    "category": "Inventory/Purchase",
    "summary": "Number every product line of your RFQs and purchase orders, on screen and on the PDF.",
    "description": """
Automatic numbering of RFQ and purchase order lines
===================================================

Adds a "No." column that numbers (1, 2, 3, ...) the product lines of every
request for quotation and purchase order, on screen and on both PDFs
(request for quotation and purchase order).

- Sections, subsections and notes are not numbered.
- Numbering follows the display order and updates when lines are reordered.
- No configuration needed.
""",
    "author": "OdooSkills",
    "website": "https://apps.odooskills.com",
    "support": "apps@odooskills.com",
    "license": "LGPL-3",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01_order_lines.png",
        "static/description/screenshot_02_pdf.png",
        "static/description/screenshot_03_rfq_pdf.png",
    ],
    "depends": ["purchase"],
    "data": [
        "views/purchase_order_views.xml",
        "report/purchase_order_templates.xml",
    ],
    "installable": True,
    "application": False,
}
