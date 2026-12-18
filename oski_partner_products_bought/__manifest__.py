# -*- coding: utf-8 -*-
{
    "name": "Products Bought",
    "version": "19.0.1.0.0",
    "category": "Sales",
    "summary": "One click on a customer: every product bought, with quantity, amount, last date and last price.",
    "description": """
Products bought by a customer
=============================

Adds a "Products Bought" smart button on the customer form. It opens one
line per product with the total quantity, the amount, the number of orders,
the date of the last order and the last net unit price (after discount).

- Only confirmed sales orders count (quotations and cancelled orders are ignored).
- The contacts of a company are included: the figures are those of the whole commercial entity.
- Computed with your own access rights: a salesperson restricted to personal
  documents only sees the products of their own orders, and companies not
  selected in the company switcher are left out.
- Amounts and prices are converted into the company currency at the order date.
- Quantities are expressed in the unit of measure of the product.
- Down payments, sections, notes and combo parent lines are ignored (the items of a combo count).
- Invoices and credit notes are not read: this module counts sales order lines only.
""",
    "author": "OdooSkills",
    "website": "https://apps.odooskills.com",
    "support": "apps@odooskills.com",
    "license": "LGPL-3",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01_customer.png",
        "static/description/screenshot_02_products.png",
    ],
    "depends": ["sale"],
    "data": [
        "security/ir.model.access.csv",
        "security/ir_rules.xml",
        "views/oski_partner_product_bought_views.xml",
        "views/res_partner_views.xml",
    ],
    "installable": True,
    "application": False,
}
