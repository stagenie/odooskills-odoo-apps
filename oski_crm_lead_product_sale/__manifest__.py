# -*- coding: utf-8 -*-
{
    "name": "Lead Products - Sale",
    "version": "19.0.1.0.0",
    "category": "Sales/CRM",
    "summary": "New quotation from an opportunity: the products of the opportunity are copied into the quotation.",
    "description": """
Lead products to quotation
==========================

With CRM Lead Products and Sales installed, the "New Quotation" button of an
opportunity now fills the quotation with the product lines of the opportunity:
product, description, quantity, unit of measure, unit price and discount.

- An opportunity without lines behaves as in standard Odoo.
- Prices are copied as entered on the opportunity, converted to the currency of the quotation; they are not recomputed from a pricelist.
- Taxes follow the product and the fiscal position of the quotation, as for any quotation line.
""",
    "author": "OdooSkills",
    "website": "https://apps.odooskills.com",
    "support": "apps@odooskills.com",
    "license": "LGPL-3",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01_quotation.png",
    ],
    "depends": ["oski_crm_lead_product", "sale_crm"],
    "data": [],
    "installable": True,
    "application": False,
    "auto_install": True,
}
