# -*- coding: utf-8 -*-
from odoo import api, fields, models


class OskiPartnerProductBought(models.TransientModel):
    _name = "oski.partner.product.bought"
    _description = "Product Bought by a Customer"
    _order = "last_date desc, id"
    # Odoo 20 reads 0 here by default (rows would vanish at once): keep the same code in 19.
    _transient_max_hours = 1.0

    partner_id = fields.Many2one("res.partner", string="Customer", required=True, readonly=True)
    product_id = fields.Many2one("product.product", string="Product", readonly=True)
    product_uom_id = fields.Many2one("uom.uom", string="Unit of Measure", readonly=True)
    # no total: rows mix products and units
    qty = fields.Float(
        string="Quantity Bought", readonly=True, digits="Product Unit",
        aggregator=None)
    currency_id = fields.Many2one("res.currency", string="Currency", readonly=True)
    amount = fields.Monetary(string="Amount Bought", currency_field="currency_id", readonly=True)
    order_count = fields.Integer(string="Number of Orders", readonly=True)
    last_date = fields.Datetime(string="Last Order Date", readonly=True)
    last_price = fields.Monetary(string="Last Net Price", currency_field="currency_id", readonly=True)

    @api.model
    def _lines_domain(self, partner):
        """Sale order lines counted for a customer (the current user's rights apply on top)."""
        return [
            ("order_id.state", "=", "sale"),
            ("order_partner_id", "child_of", partner.commercial_partner_id.id),
            ("display_type", "=", False),
            ("is_downpayment", "=", False),
            ("product_id", "!=", False),
            # a combo parent only carries the base price: its items are the real products
            ("product_id.type", "!=", "combo"),
        ]

    @api.model
    def _count_products(self, partner):
        groups = self.env["sale.order.line"]._read_group(
            self._lines_domain(partner), groupby=["product_id"], aggregates=["__count"])
        return len(groups)

    @api.model
    def _build_rows(self, partner):
        """Create one row per product bought by the commercial entity of `partner`."""
        company_currency = self.env.company.currency_id
        lines = self.env["sale.order.line"].search(
            self._lines_domain(partner), order="id")
        data = {}
        for line in lines:
            product = line.product_id
            order = line.order_id
            order_date = order.date_order or fields.Datetime.now()
            to_date = order_date.date() if order_date else fields.Date.context_today(self)
            qty = line.product_uom_qty
            if line.product_uom_id and line.product_uom_id != product.uom_id:
                qty = line.product_uom_id._compute_quantity(
                    qty, product.uom_id, round=False, raise_if_failure=False)
            line_currency = order.currency_id
            company = order.company_id or self.env.company
            amount = line_currency._convert(
                line.price_subtotal, company_currency, company, to_date)
            price = line_currency._convert(
                line.price_reduce_taxexcl, company_currency, company, to_date)
            row = data.setdefault(product, {
                "qty": 0.0, "amount": 0.0, "orders": set(),
                "last_key": None, "last_date": False, "last_price": 0.0,
            })
            row["qty"] += qty
            row["amount"] += amount
            row["orders"].add(order.id)
            key = (order_date, line.id)
            if row["last_key"] is None or key > row["last_key"]:
                row["last_key"] = key
                row["last_date"] = order_date
                row["last_price"] = price
        vals_list = [{
            "partner_id": partner.id,
            "product_id": product.id,
            "product_uom_id": product.uom_id.id,
            "qty": row["qty"],
            "currency_id": company_currency.id,
            "amount": row["amount"],
            "order_count": len(row["orders"]),
            "last_date": row["last_date"],
            "last_price": row["last_price"],
        } for product, row in data.items()]
        return self.create(vals_list)
