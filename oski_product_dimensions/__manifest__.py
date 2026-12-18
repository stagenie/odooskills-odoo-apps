# -*- coding: utf-8 -*-
{
    "name": "Product Dimensions",
    "version": "20.0.1.0.0",
    "category": "Inventory",
    "summary": "Length, width and height on the product; the volume is computed from them.",
    "description": """
Product dimensions
==================

Odoo keeps a weight and a volume on the product but no dimensions. This module
adds a length, a width and a height next to them.

- The three dimensions are entered in the length unit of the Odoo settings
  (millimeters, or feet when the volume is in cubic feet).
- When all three are filled, the volume is computed (cubic meters, or cubic
  feet). While one is missing, the volume stays as typed.
- Available on the product form and on the variant form.
""",
    "author": "OdooSkills",
    "website": "https://apps.odooskills.com",
    "support": "apps@odooskills.com",
    "license": "LGPL-3",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01_product.png",
    ],
    "depends": ["product"],
    "data": [
        "views/product_views.xml",
    ],
    "post_init_hook": "post_init_hook",
    "installable": True,
    "application": False,
}
