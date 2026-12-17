# -*- coding: utf-8 -*-
from lxml import etree, html as lxml_html

from odoo.tests import Form
from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestOskiTransferLineNumbers(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["res.lang"]._activate_lang("en_US")
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
        cls.env.user.lang = "en_US"
        cls.env.user.write({"groups_id": [(4, cls.env.ref("stock.group_production_lot").id)]})
        cls.warehouse = cls.env["stock.warehouse"].search(
            [("company_id", "=", cls.env.company.id)], limit=1)
        cls.stock = cls.warehouse.lot_stock_id
        cls.customers = cls.env.ref("stock.stock_location_customers")
        cls.partner = cls.env["res.partner"].create({"name": "Customer Oski", "lang": "en_US"})
        cls.products = cls.env["product.product"].create([
            {"name": "Oski Product %s" % n, "type": "consu", "is_storable": True}
            for n in "ABC"])
        cls.lot_product = cls.env["product.product"].create({
            "name": "Oski Lot Product", "type": "consu", "is_storable": True,
            "tracking": "lot"})
        Quant = cls.env["stock.quant"]
        for product in cls.products:
            Quant._update_available_quantity(product, cls.stock, 100)
        cls.lots = cls.env["stock.lot"].create([
            {"name": "OSKI-LOT-%s" % n, "product_id": cls.lot_product.id,
             "company_id": cls.env.company.id} for n in (1, 2)])
        # 2 + 3 in stock: a demand of 4 is reserved on two lots (two move lines).
        Quant._update_available_quantity(cls.lot_product, cls.stock, 2, lot_id=cls.lots[0])
        Quant._update_available_quantity(cls.lot_product, cls.stock, 3, lot_id=cls.lots[1])

    # ------------------------------------------------------------------ helpers
    def _picking(self, specs):
        """specs: list of (product, demand, sequence)."""
        return self.env["stock.picking"].create({
            "picking_type_id": self.warehouse.out_type_id.id,
            "partner_id": self.partner.id,
            "location_id": self.stock.id,
            "location_dest_id": self.customers.id,
            "move_ids": [(0, 0, {
                "name": product.name,  # 18: required on stock.move
                "product_id": product.id,
                "product_uom": product.uom_id.id,
                "product_uom_qty": qty,
                "sequence": seq,
                "location_id": self.stock.id,
                "location_dest_id": self.customers.id,
            }) for product, qty, seq in specs],
        })

    def _ready_picking(self, specs):
        picking = self._picking(specs)
        picking.action_confirm()
        picking.action_assign()
        self.assertEqual(picking.state, "assigned")
        return picking

    def _done(self, picking):
        picking.move_ids.picked = True
        picking._action_done()
        self.assertEqual(picking.state, "done")
        return picking

    def _move(self, picking, product):
        return picking.move_ids.filtered(lambda m: m.product_id == product)

    def _numbers(self, picking):
        return picking.move_ids.sorted(lambda m: (m.sequence, m.id)).mapped("oski_line_number")

    def _set_slip_lots(self, printed):
        group = self.env.ref("stock.group_lot_on_delivery_slip")
        self.env.user.write({"groups_id": [(4 if printed else 3, group.id)]})

    def _doc(self, report, picking):
        return lxml_html.fromstring(
            self.env["ir.actions.report"]._render_qweb_html(report, picking.ids)[0].decode())

    def _slip_table(self, picking, name):
        tables = self._doc("stock.action_report_delivery", picking).xpath(
            "//table[@name='%s']" % name)
        self.assertEqual(len(tables), 1, name)
        return tables[0]

    def _rows(self, table):
        """Check that every row has as many cells as the header (sections:
        one cell with a colspan) and return [(first cell name, text)]."""
        heads = table.xpath("./thead/tr/th")
        self.assertEqual(heads[0].get("name"), "th_oski_line_number")
        self.assertEqual(heads[0].text_content().strip(), "No.")
        rows = []
        for tr in table.xpath("./tbody/tr"):
            tds = tr.xpath("./td")
            if len(tds) == 1 and tds[0].get("colspan"):
                rows.append(("section", tds[0].text_content().strip()))
                continue
            self.assertEqual(len(tds), len(heads), etree.tostring(tr))
            rows.append((tds[0].get("name"), tds[0].text_content().strip()))
        return rows

    def _numbers_in(self, table):
        return [text for name, text in self._rows(table) if name == "td_oski_line_number"]

    # -------------------------------------------------------------------- tests
    def test_moves_numbered(self):
        a, b, c = self.products
        picking = self._picking([(a, 1, 10), (b, 1, 20), (c, 1, 30)])
        self.assertEqual(self._numbers(picking), [1, 2, 3])
        # Resequencing renumbers.
        self._move(picking, a).sequence = 50
        self._move(picking, c).sequence = 1
        self.assertEqual(self._move(picking, c).oski_line_number, 1)
        self.assertEqual(self._move(picking, b).oski_line_number, 2)
        self.assertEqual(self._move(picking, a).oski_line_number, 3)
        # Removing a move renumbers the following ones.
        self._move(picking, b).unlink()
        self.assertEqual(self._move(picking, a).oski_line_number, 2)
        # A move outside any transfer has no number.
        lone = self.env["stock.move"].create({
            "name": a.name,
            "product_id": a.id, "product_uom": a.uom_id.id, "product_uom_qty": 1,
            "location_id": self.stock.id, "location_dest_id": self.customers.id})
        self.assertEqual(lone.oski_line_number, 0)
        # Each transfer is numbered on its own.
        other = self._picking([(c, 1, 10)])
        self.assertEqual(self._numbers(other), [1])

    def test_lot_lines_share_number(self):
        a, b, _c = self.products
        picking = self._ready_picking([(a, 1, 10), (self.lot_product, 4, 20), (b, 1, 30)])
        lot_move = self._move(picking, self.lot_product)
        self.assertEqual(len(lot_move.move_line_ids), 2)
        self.assertEqual(lot_move.move_line_ids.mapped("oski_line_number"), [2, 2])
        self.assertEqual(self._move(picking, b).move_line_ids.oski_line_number, 3)
        self._done(picking)
        self.assertEqual(lot_move.move_line_ids.mapped("oski_line_number"), [2, 2])

    def test_backorder_restarts(self):
        a, b, c = self.products
        picking = self._ready_picking([(a, 5, 10), (b, 5, 20), (c, 5, 30)])
        self._move(picking, a).quantity = 5
        self._move(picking, b).quantity = 2
        self._move(picking, c).quantity = 0
        (self._move(picking, a) | self._move(picking, b)).picked = True
        picking.with_context(cancel_backorder=False)._action_done()
        self.assertEqual(picking.state, "done")
        backorder = picking.backorder_ids
        self.assertEqual(len(backorder), 1)
        self.assertEqual(self._move(picking, a).oski_line_number, 1)
        self.assertEqual(self._move(picking, b).oski_line_number, 2)
        self.assertEqual(backorder.move_ids.mapped("product_id"), b | c)
        self.assertEqual(self._move(backorder, b).oski_line_number, 1)
        self.assertEqual(self._move(backorder, c).oski_line_number, 2)

    def test_delivery_slip_pdf_numbers(self):
        a, b, c = self.products
        # 1. Ready: move table.
        picking = self._ready_picking([(a, 1, 10), (self.lot_product, 4, 20), (b, 1, 30)])
        table = self._slip_table(picking, "stock_move_table")
        self.assertEqual(self._numbers_in(table), ["1", "2", "3"])

        # 2. Done, lots printed: one row per move line, lot lines share the number.
        self._set_slip_lots(True)
        self._done(picking)
        table = self._slip_table(picking, "stock_move_line_table")
        self.assertTrue(table.xpath(".//th[@name='lot_serial']"))
        self.assertEqual(self._numbers_in(table), ["1", "2", "2", "3"])

        # 3. Done, lots not printed: grouped lines (product / description / unit).
        self._set_slip_lots(False)
        table = self._slip_table(picking, "stock_move_line_table")
        self.assertFalse(table.xpath(".//th[@name='lot_serial']"))
        self.assertEqual(self._numbers_in(table), ["1", "2", "3"])

        # 4. Packages: package section, then "no package" section.
        pack_picking = self._ready_picking([(a, 1, 10), (b, 1, 20), (c, 1, 30)])
        package = self.env["stock.quant.package"].create({"name": "OSKI-PACK"})
        self._move(pack_picking, b).move_line_ids.result_package_id = package
        self._done(pack_picking)
        table = self._slip_table(pack_picking, "stock_move_line_table")
        rows = self._rows(table)
        self.assertEqual([r for r in rows if r[0] == "section"][0][1], "OSKI-PACK")
        self.assertEqual(self._numbers_in(table), ["2", "1", "3"])
        self._set_slip_lots(True)
        # Step 2 consumed 4 lot units: put 2 back on each lot (two move lines again).
        for lot in self.lots:
            self.env["stock.quant"]._update_available_quantity(
                self.lot_product, self.stock, 2, lot_id=lot)
        pack_lot =self._ready_picking([(a, 1, 10), (self.lot_product, 4, 20)])
        self._move(pack_lot, self.lot_product).move_line_ids.result_package_id = \
            self.env["stock.quant.package"].create({"name": "OSKI-PACK-LOT"})
        self._done(pack_lot)
        table = self._slip_table(pack_lot, "stock_move_line_table")
        self.assertEqual(self._numbers_in(table), ["2", "2", "1"])
        self._set_slip_lots(False)

        # 5. Partial delivery: the "remaining quantities" table is unchanged
        #    and aligned; the backorder slip starts again at 1.
        partial = self._ready_picking([(a, 5, 10), (b, 5, 20)])
        self._move(partial, b).quantity = 2
        partial.move_ids.picked = True
        partial.with_context(cancel_backorder=False)._action_done()
        self.assertEqual(self._numbers_in(
            self._slip_table(partial, "stock_move_line_table")), ["1", "2"])
        bo_table = self._slip_table(partial, "stock_backorder_table")
        n_head = len(bo_table.xpath("./thead/tr/th"))
        self.assertFalse(bo_table.xpath(".//th[@name='th_oski_line_number']"))
        bo_rows = bo_table.xpath("./tbody/tr")
        self.assertTrue(bo_rows)
        for tr in bo_rows:
            self.assertEqual(len(tr.xpath("./td")), n_head)
        backorder = partial.backorder_ids
        self.assertEqual(self._numbers_in(
            self._slip_table(backorder, "stock_move_table")), ["1"])

    def test_picking_operations_pdf_numbers(self):
        # 18: one row per move line; the lot lines of a move share its number.
        a, b, _c = self.products
        picking = self._ready_picking([(a, 1, 10), (self.lot_product, 4, 20), (b, 1, 30)])
        tables = self._doc("stock.action_report_picking", picking).xpath(
            "//table[.//th[@name='th_oski_line_number']]")
        self.assertEqual(len(tables), 1)
        rows = self._rows(tables[0])
        self.assertEqual(len(rows), 4)
        self.assertEqual({name for name, _text in rows}, {"td_oski_line_number"})
        self.assertEqual(sorted(text for _name, text in rows), ["1", "2", "2", "3"])

    def test_unsaved_transfer_numbered(self):
        """18: new lines of the Operations tab (move_ids_without_package)."""
        a, b, _c = self.products
        picking = self.env["stock.picking"].new({
            "picking_type_id": self.warehouse.out_type_id.id,
            "location_id": self.stock.id,
            "location_dest_id": self.customers.id,
            "move_ids_without_package": [(0, 0, {
                "product_id": product.id, "product_uom": product.uom_id.id,
                "product_uom_qty": 1, "sequence": seq, "name": product.name,
                "location_id": self.stock.id, "location_dest_id": self.customers.id,
            }) for product, seq in ((a, 20), (b, 10))],
        })
        moves = picking.move_ids_without_package
        self.assertEqual(len(moves), 2)
        self.assertEqual(
            {m.product_id: m.oski_line_number for m in moves}, {b: 1, a: 2})

    def test_deleted_unsaved_line_not_counted(self):
        """18: a line removed in the form, before saving, leaves the numbering."""
        a, b, c = self.products
        picking = self._picking([(a, 1, 10), (b, 1, 20), (c, 1, 30)])
        with Form(picking) as form:
            form.move_ids_without_package.remove(index=1)
            numbers = []
            for i in range(len(form.move_ids_without_package)):
                with form.move_ids_without_package.edit(i) as line:
                    numbers.append((line.product_id, line.oski_line_number))
            self.assertEqual(numbers, [(a, 1), (c, 2)])
        self.assertEqual(self._numbers(picking), [1, 2])
