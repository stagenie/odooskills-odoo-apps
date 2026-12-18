# -*- coding: utf-8 -*-
{
    "name": "Quotation Revisions",
    "version": "18.0.1.0.0",
    "category": "Sales",
    "summary": "Keep a numbered history of every quotation version and restore any of them, with the revision number on the PDF.",
    "description": """
Quotation revisions
===================

Negotiating a quotation usually means changing it again and again. This
module keeps the history.

- A "New Revision" button on draft and sent quotations saves a snapshot of
  the quotation (lines, sections, notes, discounts, taxes, totals,
  pricelist, payment terms) and increments the revision number.
- The "Revisions" tab lists every saved version, read-only.
- "Restore" puts a saved version back on the quotation. The current state is
  saved first, so nothing is ever lost.
- The PDF title shows the revision number (" - Rev. 2") once the quotation
  has been revised.
- Confirmed and cancelled orders cannot be revised or restored.
""",
    "author": "OdooSkills",
    "website": "https://apps.odooskills.com",
    "support": "apps@odooskills.com",
    "license": "LGPL-3",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01_revisions.png",
        "static/description/screenshot_02_version.png",
        "static/description/screenshot_03_pdf.png",
    ],
    "depends": ["sale"],
    "data": [
        "security/ir.model.access.csv",
        "security/oski_sale_quotation_revision_security.xml",
        "views/oski_sale_order_revision_views.xml",
        "views/sale_order_views.xml",
        "report/sale_report.xml",
    ],
    "installable": True,
    "application": False,
}
