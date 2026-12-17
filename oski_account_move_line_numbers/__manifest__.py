# -*- coding: utf-8 -*-
{
    "name": "Invoice Line Numbers",
    "version": "20.0.1.0.0",
    "category": "Accounting/Accounting",
    "summary": "Number the product lines of invoices, credit notes and vendor bills, on screen and on the PDF.",
    "description": """
Invoice Line Numbers
====================

Adds a "No." column that numbers (1, 2, 3, ...) the product lines of
customer invoices, credit notes and vendor bills, on screen and on the
printed PDF.

- Sections, subsections and notes are not numbered.
- Numbering follows the display order of the lines.
- The column is first in the invoice lines table and at the start of the PDF.
""",
    "author": "OdooSkills",
    "website": "https://apps.odooskills.com",
    "support": "apps@odooskills.com",
    "license": "LGPL-3",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01_invoice.png",
        "static/description/screenshot_02_pdf.png",
    ],
    "depends": ["account"],
    "data": [
        "views/account_move_views.xml",
        "report/report_invoice.xml",
    ],
    "installable": True,
    "application": False,
}
