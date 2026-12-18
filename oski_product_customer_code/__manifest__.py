# -*- coding: utf-8 -*-
{
    "name": "Customer Product Codes",
    "version": "18.0.1.0.0",
    "category": "Sales",
    "summary": "Store each customer's own product code and name; they appear in the sale line description and on the invoice.",
    "description": """
Customer product codes
======================

Many customers order with their own reference. This module keeps them.

- A "Customer Codes" table: customer, product (template, optionally one
  variant), the customer's code and name, company.
- The sale order line description becomes "[customer code] customer name",
  the same way Odoo does it for vendors on purchase orders. The invoice,
  the portal and the e-mails reuse the line description as is.
- The code of the commercial entity applies to its contacts and delivery
  addresses. A variant code beats a template code. A code of another company
  is never used.
- Changing the customer on a quotation refreshes the descriptions that were
  not edited by hand.
- A "Customer Codes" tab on the product and a smart button on the customer.
""",
    "author": "OdooSkills",
    "website": "https://apps.odooskills.com",
    "support": "apps@odooskills.com",
    "license": "LGPL-3",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01_codes.png",
        "static/description/screenshot_02_quotation.png",
        "static/description/screenshot_03_product.png",
    ],
    "depends": ["sale"],
    "data": [
        "security/ir.model.access.csv",
        "security/oski_product_customer_code_security.xml",
        "views/oski_product_customer_code_views.xml",
        "views/product_template_views.xml",
        "views/res_partner_views.xml",
        "views/menus.xml",
    ],
    "installable": True,
    "application": False,
}
