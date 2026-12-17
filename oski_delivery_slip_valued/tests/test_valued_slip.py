# -*- coding: utf-8 -*-
import base64
import io

from odoo import Command
from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestValuedSlip(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # --load-language=fr_FR,... makes the admin user French and deactivates en_US: tests read English
        cls.env["res.lang"]._activate_lang("en_US")
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
        cls.company = cls.env.company
        cls.partner = cls.env["res.partner"].create({"name": "Valued Client", "lang": "en_US"})
        cls.tax = cls.env["account.tax"].create({
            "name": "VAT 15", "amount": 15.0, "amount_type": "percent",
            "type_tax_use": "sale", "company_id": cls.company.id,
        })
        cls.product = cls.env["product.product"].create({
            "name": "Widget", "type": "consu", "is_storable": True, "list_price": 10.0,
        })
        cls.env["stock.quant"]._update_available_quantity(
            cls.product, cls.env["stock.warehouse"].search(
                [("company_id", "=", cls.company.id)], limit=1).lot_stock_id, 100.0)
        cls.company.oski_delivery_valued_default = True

    def _order(self, currency=None, qty=5, discount=10.0, tax=True):
        vals = {
            "partner_id": self.partner.id,
            "order_line": [Command.create({
                "product_id": self.product.id, "product_uom_qty": qty,
                "price_unit": 10.0, "discount": discount,
                "tax_id": [Command.set(self.tax.ids if tax else [])],
            })],
        }
        if currency:
            vals["pricelist_id"] = self.env["product.pricelist"].create(
                {"name": "P " + currency.name, "currency_id": currency.id}).id
        order = self.env["sale.order"].create(vals)
        order.action_confirm()
        return order, order.picking_ids[0]

    def _validate(self, picking, qty=None):
        if qty is not None:
            picking.move_ids.quantity = qty
        else:
            picking.move_ids.quantity = picking.move_ids.product_uom_qty
        picking.with_context(skip_backorder=True, skip_sms=True).button_validate()

    def _html(self, picking):
        html, _fmt = self.env["ir.actions.report"]._render_qweb_html(
            "stock.action_report_delivery", picking.ids)
        return html.decode()

    def test_full_delivery_values(self):
        _order, picking = self._order()
        self._validate(picking)
        move = picking.move_ids
        self.assertEqual(move.oski_price_unit, 10.0)
        self.assertEqual(move.oski_discount, 10.0)
        self.assertEqual(move.oski_subtotal, 45.0)
        self.assertEqual(move.oski_tax_amount, 6.75)
        self.assertEqual(picking.oski_amount_untaxed, 45.0)
        self.assertEqual(picking.oski_amount_tax, 6.75)
        self.assertEqual(picking.oski_amount_total, 51.75)

    def test_partial_foreign_currency(self):
        eur = self.env.ref("base.EUR")
        eur.active = True
        _order, picking = self._order(currency=eur)
        self._validate(picking, qty=3)
        move = picking.move_ids
        self.assertEqual(move.oski_currency_id, eur)
        self.assertEqual(move.oski_subtotal, 27.0)
        self.assertEqual(picking.oski_currency_id, eur)
        self.assertEqual(picking.oski_amount_untaxed, 27.0)

    def test_move_without_sale_line(self):
        _order, picking = self._order()
        extra = self.env["product.product"].create({
            "name": "Free extra", "type": "consu", "list_price": 99.0})
        self.env["stock.move"].create({
            "name": "Extra", "description_picking": "Extra", "product_id": extra.id,
            "product_uom_qty": 2, "product_uom": extra.uom_id.id,
            "picking_id": picking.id,
            "location_id": picking.location_id.id,
            "location_dest_id": picking.location_dest_id.id,
        })
        extra_move = picking.move_ids.filtered(lambda m: m.product_id == extra)
        extra_move.quantity = 2
        self.assertEqual(extra_move.oski_subtotal, 0.0)
        self.assertEqual(extra_move.oski_price_unit, 0.0)
        picking.move_ids.filtered(lambda m: m != extra_move).quantity = 5
        self.assertEqual(picking.oski_amount_untaxed, 45.0)
        self.assertEqual(picking.oski_amount_total, 51.75)
        html = self._html(picking)
        self.assertIn("oski_valued_totals", html)
        self.assertIn("Free extra", html)

    def test_partner_no_overrides_company_yes(self):
        _order, picking = self._order()
        self.assertTrue(picking.oski_is_valued)
        self.partner.oski_delivery_valued = "no"
        picking.invalidate_recordset()
        self.assertFalse(picking.oski_is_valued)
        self.assertNotIn("oski_valued_totals", self._html(picking))
        self.partner.oski_delivery_valued = "yes"
        self.company.oski_delivery_valued_default = False
        picking.invalidate_recordset()
        self.assertTrue(picking.oski_is_valued)

    def test_contact_reads_commercial_partner(self):
        contact = self.env["res.partner"].create({
            "name": "Contact", "parent_id": self.partner.id, "type": "contact"})
        self.partner.oski_delivery_valued = "no"
        picking = self.env["stock.picking"].new({
            "partner_id": contact.id,
            "picking_type_id": self.env["stock.picking.type"].search(
                [("code", "=", "outgoing"), ("company_id", "=", self.company.id)], limit=1).id,
        })
        self.assertFalse(picking.oski_is_valued)

    def test_slip_html_has_prices(self):
        _order, picking = self._order()
        # Not done: move table.
        html = self._html(picking)
        self.assertIn("th_sm_price", html)
        self.assertIn("oski_valued_totals", html)
        self.assertIn("51.75", html)
        # Done: move-line table.
        self._validate(picking)
        html = self._html(picking)
        self.assertIn("th_sml_price", html)
        self.assertIn("td_sml_subtotal", html)
        self.assertIn("45.00", html)
        self.assertIn("51.75", html)

    def test_backorder_table_has_prices(self):
        _order, picking = self._order()
        picking.move_ids.quantity = 3
        wizard_action = picking.with_context(skip_sms=True).button_validate()
        wizard = self.env["stock.backorder.confirmation"].with_context(
            **wizard_action["context"]).create({})
        wizard.process()
        backorder = picking.backorder_ids
        self.assertTrue(backorder)
        html = self._html(picking)
        self.assertIn("th_sb_price", html)
        self.assertIn("td_sb_subtotal", html)

    def test_same_product_two_prices(self):
        order = self.env["sale.order"].create({
            "partner_id": self.partner.id,
            "order_line": [
                Command.create({"product_id": self.product.id, "product_uom_qty": 2,
                                "price_unit": 10.0, "tax_id": [Command.set([])]}),
                Command.create({"product_id": self.product.id, "product_uom_qty": 2,
                                "price_unit": 12.0, "tax_id": [Command.set([])]}),
            ],
        })
        order.action_confirm()
        picking = order.picking_ids[0]
        for move in picking.move_ids:
            move.quantity = move.product_uom_qty
        picking.with_context(skip_backorder=True, skip_sms=True).button_validate()
        self.assertEqual(picking.state, "done")
        self.assertEqual(picking.oski_amount_untaxed, 44.0)
        html = self._html(picking)
        self.assertIn("44.00", html)
        # Only one row for the product; its unit price is ambiguous so it is not printed.
        self.assertEqual(html.count('name="td_sml_price"'), 1)
        self.assertNotIn("10.00", html.split("td_sml_price")[1].split("</tr>")[0].split("td_sml_subtotal")[0])
        self.assertNotIn("12.00", html.split("td_sml_price")[1].split("td_sml_subtotal")[0])

    def test_tax_included_price(self):
        tax = self.env["account.tax"].create({
            "name": "VAT 20 incl", "amount": 20.0, "amount_type": "percent",
            "type_tax_use": "sale", "price_include_override": "tax_included",
            "company_id": self.company.id,
        })
        order = self.env["sale.order"].create({
            "partner_id": self.partner.id,
            "order_line": [Command.create({
                "product_id": self.product.id, "product_uom_qty": 1,
                "price_unit": 120.0, "tax_id": [Command.set(tax.ids)]})],
        })
        order.action_confirm()
        picking = order.picking_ids[0]
        self._validate(picking)
        self.assertEqual(picking.oski_amount_untaxed, 100.0)
        self.assertEqual(picking.oski_amount_tax, 20.0)
        self.assertEqual(picking.oski_amount_total, 120.0)

    def test_not_valued_no_columns(self):
        self.company.oski_delivery_valued_default = False
        _order, picking = self._order()
        html = self._html(picking)
        self.assertNotIn("th_sm_price", html)
        self.assertNotIn("oski_valued_totals", html)

    def test_stamp_and_totals_together(self):
        if not self.env["ir.module.module"].search_count(
                [("name", "=", "oski_report_stamp_signature_stock"), ("state", "=", "installed")]):
            self.skipTest("stamp stock glue not installed")
        from PIL import Image
        buf = io.BytesIO()
        Image.new("RGB", (40, 20), (200, 30, 30)).save(buf, "PNG")
        self.company.write({
            "oski_stamp_image": base64.b64encode(buf.getvalue()),
            "oski_stamp_picking": True,
        })
        _order, picking = self._order()
        html = self._html(picking)
        self.assertIn("oski_valued_totals", html)
        self.assertIn("oski_stamp_block", html)
        self.assertIn("51.75", html)

    def test_other_product_on_sale_line_unpriced(self):
        order, picking = self._order()
        line = order.order_line
        leg = self.env["product.product"].create({"name": "Table leg", "type": "consu"})
        self.env["stock.move"].create({
            "name": "Table leg", "description_picking": "Table leg", "product_id": leg.id,
            "product_uom_qty": 4, "product_uom": leg.uom_id.id,
            "picking_id": picking.id, "sale_line_id": line.id,
            "location_id": picking.location_id.id,
            "location_dest_id": picking.location_dest_id.id,
        })
        leg_move = picking.move_ids.filtered(lambda m: m.product_id == leg)
        leg_move.quantity = 4
        picking.move_ids.filtered(lambda m: m != leg_move).quantity = 5
        self.assertEqual(leg_move.oski_price_unit, 0.0)
        self.assertEqual(leg_move.oski_subtotal, 0.0)
        self.assertEqual(leg_move._oski_row_values(4), {})
        self.assertEqual(picking.oski_amount_untaxed, 45.0)
        self.assertEqual(picking.oski_amount_total, 51.75)
        self.assertFalse(leg_move._oski_is_priced())
        html = self._html(picking)
        self.assertIn("Table leg", html)
        self.assertEqual(html.count('name="td_sm_subtotal"'), 2)
        self.assertIn('<td name="td_sm_price"></td>', html)
        # A unit that cannot be converted to the sale line unit never breaks the slip.
        meter = self.env.ref("uom.product_uom_meter", raise_if_not_found=False)
        if meter:
            odd = self.env["stock.move"].new({
                "product_id": self.product.id, "sale_line_id": line.id,
                "product_uom": meter.id, "product_uom_qty": 2})
            odd._oski_amounts(2.0)

    def test_kit_components_unpriced(self):
        if "mrp.bom" not in self.env:
            self.skipTest("mrp not installed")
        kit = self.env["product.product"].create({"name": "Kit table", "type": "consu"})
        leg = self.env["product.product"].create({"name": "Kit leg", "type": "consu"})
        top = self.env["product.product"].create({"name": "Kit top", "type": "consu"})
        self.env["mrp.bom"].create({
            "product_tmpl_id": kit.product_tmpl_id.id, "type": "phantom", "product_qty": 1,
            "bom_line_ids": [Command.create({"product_id": leg.id, "product_qty": 4}),
                             Command.create({"product_id": top.id, "product_qty": 1})],
        })
        order = self.env["sale.order"].create({
            "partner_id": self.partner.id,
            "order_line": [
                Command.create({"product_id": kit.id, "product_uom_qty": 1, "price_unit": 100.0,
                                "tax_id": [Command.set([])]}),
                Command.create({"product_id": self.product.id, "product_uom_qty": 5,
                                "price_unit": 10.0, "discount": 10.0,
                                "tax_id": [Command.set(self.tax.ids)]}),
            ],
        })
        order.action_confirm()
        picking = order.picking_ids[0]
        components = picking.move_ids.filtered(lambda m: m.product_id in (leg | top))
        self.assertEqual(len(components), 2)
        self.assertTrue(all(m.sale_line_id.product_id == kit for m in components))
        for move in picking.move_ids:
            move.quantity = move.product_uom_qty
        picking.with_context(skip_backorder=True, skip_sms=True).button_validate()
        self.assertEqual(picking.state, "done")
        self.assertEqual(sum(components.mapped("oski_subtotal")), 0.0)
        self.assertEqual(picking.oski_amount_untaxed, 45.0)
        self.assertEqual(picking.oski_amount_total, 51.75)
        html = self._html(picking)
        self.assertIn("Kit leg", html)
        self.assertNotIn("400.00", html)
        self.assertNotIn("500.00", html)
        self.assertIn("51.75", html)
        self.assertFalse(any(m._oski_is_priced() for m in components))
