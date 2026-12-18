# -*- coding: utf-8 -*-
{
    "name": "CRM Lead Products",
    "version": "19.0.1.0.0",
    "category": "Sales/CRM",
    "summary": "Products on opportunities: quantity, unit, price, discount and subtotal, with the expected revenue following the lines.",
    "description": """
Products on opportunities
=========================

Adds a "Products" tab on the opportunity form. Each line holds a product, a
description, a quantity, a unit of measure, a unit price, a discount and a
subtotal.

- Prices are in the currency of the company of the opportunity (an opportunity has no pricelist); the default unit price is the sales price of the product.
- Taxes are not handled: the subtotal is untaxed.
- As soon as an opportunity has at least one line, its expected revenue follows the untaxed total of the lines. Without lines the expected revenue stays a free amount, as in Odoo.
- When the last line is removed, the expected revenue keeps its last value and can be edited again.
- An optional column of the number of lines is available in the pipeline list.
- Salespeople see and edit the lines of the opportunities they can open; sales managers have full access.
""",
    "author": "OdooSkills",
    "website": "https://apps.odooskills.com",
    "support": "apps@odooskills.com",
    "license": "LGPL-3",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01_products.png",
    ],
    "depends": ["crm", "product"],
    "data": [
        "security/ir.model.access.csv",
        "security/ir_rules.xml",
        "views/crm_lead_views.xml",
    ],
    "installable": True,
    "application": False,
}
