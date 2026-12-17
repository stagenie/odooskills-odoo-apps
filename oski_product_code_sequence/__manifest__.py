# -*- coding: utf-8 -*-
{
    "name": "Product Code Sequence",
    "version": "20.0.1.0.0",
    "category": "Sales/Sales",
    "summary": "Give every new product an automatic internal reference from a sequence, per category if you want.",
    "description": """
Automatic product internal reference
====================================

- A new product or variant created without an internal reference receives
  one from a sequence (ART00001 by default).
- A product category can carry its own sequence; a category without one
  uses the sequence of its parent category, then the general sequence.
- A reference typed by the user is never overwritten.
- A duplicated product receives a new reference.
- "Assign Internal Reference" action on the product lists for existing
  products without reference.
- "Duplicate Reference" filter on the product lists.
""",
    "author": "OdooSkills",
    "website": "https://apps.odooskills.com",
    "support": "apps@odooskills.com",
    "license": "LGPL-3",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01_products.png",
        "static/description/screenshot_02_category.png",
        "static/description/screenshot_03_duplicates.png",
    ],
    "depends": ["product"],
    "data": [
        "data/ir_sequence.xml",
        "data/ir_actions_server.xml",
        "views/product_category_views.xml",
        "views/product_search_views.xml",
    ],
    "installable": True,
    "application": False,
}
