# -*- coding: utf-8 -*-
{
    "name": "Internal Purchase Request",
    "version": "18.0.1.0.0",
    "category": "Supply Chain/Purchase",
    "summary": "Employees request purchases, an approver validates, buyers turn them into RFQs grouped by vendor.",
    "description": """
Internal purchase requests: any employee lists what he needs, one approver
validates or refuses with a reason, then the requests become requests for
quotation grouped by vendor. Ordered quantities are followed per line; a
cancelled RFQ frees the quantity again.
""",
    "author": "OdooSkills",
    "website": "https://apps.odooskills.com",
    "support": "apps@odooskills.com",
    "license": "LGPL-3",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01_requests.png",
        "static/description/screenshot_02_submitted.png",
        "static/description/screenshot_03_ordered.png",
        "static/description/screenshot_04_rfq.png",
        "static/description/screenshot_05_phone.png",
    ],
    "depends": ["purchase", "mail"],
    "data": [
        "security/oski_purchase_request_security.xml",
        "security/ir.model.access.csv",
        "data/ir_sequence.xml",
        "views/oski_purchase_request_views.xml",
        "views/menus.xml",
    ],
    "installable": True,
    "application": False,
}
