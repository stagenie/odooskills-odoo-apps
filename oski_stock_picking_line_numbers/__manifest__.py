# -*- coding: utf-8 -*-
{
    "name": "Transfer Line Numbers",
    "version": "20.0.1.0.0",
    "category": "Inventory/Inventory",
    "summary": "Number the lines of your transfers, on screen, on the delivery slip and on the picking operations PDF.",
    "description": """
Automatic numbering of transfer lines
=====================================

Adds a "No." column that numbers (1, 2, 3, ...) the lines (stock moves) of
every transfer: receipts, deliveries and internal transfers.

- On screen: first column of the Operations tab.
- Delivery slip PDF: before validation (move table) and after validation
  (detailed lines, lot/serial lines and grouped lines).
- Picking operations PDF.
- Lot/serial lines of a move keep the number of their move.
- A backorder starts again at 1.
- No configuration needed.
""",
    "author": "OdooSkills",
    "website": "https://apps.odooskills.com",
    "support": "apps@odooskills.com",
    "license": "LGPL-3",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01_delivery.png",
        "static/description/screenshot_02_slip.png",
    ],
    "depends": ["stock"],
    "data": [
        "views/stock_picking_views.xml",
        "report/stock_report_templates.xml",
    ],
    "installable": True,
    "application": False,
}
