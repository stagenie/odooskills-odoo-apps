# -*- coding: utf-8 -*-
import lxml.html

from odoo import Command
from odoo.addons.account.tests.common import AccountTestInvoicingCommon
from odoo.tests import Form, tagged


@tagged("post_install", "-at_install")
class TestInvoiceLineNumbers(AccountTestInvoicingCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["res.lang"]._activate_lang("en_US")
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
        cls.partner = cls.env["res.partner"].create({"name": "OALN Partner", "lang": "en_US"})

    def _product(self, name, sequence):
        return Command.create({
            "name": name, "quantity": 1, "price_unit": 10.0, "sequence": sequence,
        })

    def _section(self, name, sequence, display_type="line_section"):
        return Command.create({
            "name": name, "display_type": display_type, "sequence": sequence,
        })

    def _invoice(self, move_type="out_invoice", lines=None):
        return self.env["account.move"].create({
            "move_type": move_type,
            "partner_id": self.partner.id,
            "invoice_date": "2026-01-15",
            "invoice_line_ids": lines or [
                self._product("Alpha", 10), self._product("Beta", 20)],
        })

    def _numbers(self, move):
        lines = move.invoice_line_ids.sorted(lambda l: (l.sequence, l.id))
        return [(l.name, l.oski_line_number) for l in lines]

    def test_numbers_skip_sections_and_notes(self):
        move = self._invoice(lines=[
            self._section("Sec", 5),
            self._product("Alpha", 10),
            self._section("Sub", 12, "line_subsection"),
            Command.create({"name": "Note", "display_type": "line_note", "sequence": 15}),
            self._product("Beta", 20),
            self._product("Gamma", 30),
        ])
        self.assertEqual(self._numbers(move), [
            ("Sec", 0), ("Alpha", 1), ("Sub", 0), ("Note", 0), ("Beta", 2), ("Gamma", 3)])
        # tax / payment term (technical) lines are never numbered
        technical = move.line_ids - move.invoice_line_ids
        self.assertTrue(technical)
        self.assertEqual(set(technical.mapped("oski_line_number")), {0})

    def test_numbers_follow_display_order(self):
        move = self._invoice(lines=[
            self._product("Alpha", 10), self._product("Beta", 20), self._product("Gamma", 30)])
        by_name = {l.name: l for l in move.invoice_line_ids}
        by_name["Gamma"].sequence = 1
        by_name["Alpha"].sequence = 50
        self.assertEqual(self._numbers(move), [("Gamma", 1), ("Beta", 2), ("Alpha", 3)])
        by_name["Beta"].unlink()
        self.assertEqual(self._numbers(move), [("Gamma", 1), ("Alpha", 2)])

    def test_new_lines_in_form(self):
        """Non-stored compute must also work on unsaved (NewId) lines."""
        with Form(self.env["account.move"].with_context(default_move_type="out_invoice")) as form:
            form.partner_id = self.partner
            for name in ("One", "Two"):
                with form.invoice_line_ids.new() as line:
                    line.name = name
                    line.price_unit = 5.0
            with form.invoice_line_ids.new() as line:
                line.display_type = "line_section"
                line.name = "Sec"
            with form.invoice_line_ids.new() as line:
                line.name = "Three"
                line.price_unit = 5.0
        move = form.save()
        self.assertEqual(
            [n for _name, n in self._numbers(move)], [1, 2, 0, 3])
        # NewId lines on a draft record
        new = self.env["account.move.line"].new({"name": "x", "display_type": "product"})
        self.assertEqual(new.oski_line_number, 0)
        virtual = self.env["account.move"].new({"move_type": "out_invoice"})
        virtual.invoice_line_ids = [
            Command.create({"name": "a"}),
            Command.create({"name": "b"}),
        ]
        line_a, line_b = virtual.invoice_line_ids
        line_b.sequence = line_a.sequence - 1
        self.assertEqual((line_b.oski_line_number, line_a.oski_line_number), (1, 2))

    def test_credit_note_and_vendor_bill(self):
        for move_type in ("out_refund", "in_invoice", "in_refund"):
            move = self._invoice(move_type, lines=[
                self._product("Alpha", 10), self._section("Sec", 15), self._product("Beta", 20)])
            self.assertEqual(
                self._numbers(move), [("Alpha", 1), ("Sec", 0), ("Beta", 2)], move_type)

    def test_journal_entry_not_numbered(self):
        account = self.company_data["default_account_revenue"]
        entry = self.env["account.move"].create({
            "move_type": "entry",
            "line_ids": [
                Command.create({"name": "d", "account_id": account.id, "debit": 10.0}),
                Command.create({"name": "c", "account_id": account.id, "credit": 10.0}),
            ],
        })
        self.assertEqual(len(entry.line_ids), 2)
        self.assertEqual(set(entry.line_ids.mapped("oski_line_number")), {0})

    # ---- PDF ----

    def _render(self, report_ref, move):
        html = self.env["ir.actions.report"]._render_qweb_html(
            report_ref, move.ids, data={"report_type": "pdf"})[0]
        root = lxml.html.fromstring(html)
        table = root.xpath("//table[@name='invoice_line_table']")[0]
        header = table.xpath("./thead/tr/th")
        rows = table.xpath("./tbody/tr")
        return header, rows

    @staticmethod
    def _cells(row):
        # mobile-only cells carry d-none in PDF mode
        return [c for c in row.xpath("./td") if "d-none" not in (c.get("class") or "").split()]

    def _check_pdf(self, report_ref):
        move = self._invoice(lines=[
            self._section("Sec", 5),
            self._product("Alpha", 10),
            Command.create({"name": "Note text", "display_type": "line_note", "sequence": 15}),
            self._product("Beta", 20),
            self._section("Sec 2", 25),
            self._product("Gamma", 30),
        ])
        header, rows = self._render(report_ref, move)
        self.assertEqual(header[0].get("name"), "th_oski_line_number")
        self.assertEqual("".join(header[0].itertext()).strip(), "No.")
        self.assertEqual(len(rows), 6)
        numbers = []
        for row in rows:
            cells = self._cells(row)
            first = "".join(cells[0].itertext()).strip()
            cls = row.get("class") or ""
            if "o_line_section" in cls:
                self.assertEqual(first, "")
                self.assertEqual(sum(int(c.get("colspan", 1)) for c in cells), len(header))
            elif "o_line_note" in cls:
                self.assertEqual(first, "")
                self.assertEqual(len(cells), 2)
            else:
                numbers.append(first)
                self.assertEqual(sum(int(c.get("colspan", 1)) for c in cells), len(header))
                self.assertEqual(len(cells), len(header))
        self.assertEqual(numbers, ["1", "2", "3"])

    def test_pdf_prints_numbers(self):
        self._check_pdf("account.account_invoices_without_payment")

    def test_pdf_with_payments(self):
        self._check_pdf("account.account_invoices")

    def test_pdf_collapsed_section_rows_aligned(self):
        move = self._invoice(lines=[
            Command.create({"name": "Bundle", "display_type": "line_section",
                            "sequence": 5, "collapse_composition": True}),
            self._product("Alpha", 10),
            self._product("Beta", 20),
        ])
        header, rows = self._render("account.account_invoices_without_payment", move)
        self.assertTrue(rows)
        for row in rows:
            cells = self._cells(row)
            self.assertEqual(
                sum(int(c.get("colspan", 1)) for c in cells), len(header),
                "row misaligned: %s" % "".join(row.itertext()).strip())

    def test_pdf_collapsed_prices_rows_aligned(self):
        move = self._invoice(lines=[
            Command.create({"name": "Bundle", "display_type": "line_section",
                            "sequence": 5, "collapse_prices": True}),
            self._product("Alpha", 10),
            self._product("Beta", 20),
        ])
        header, rows = self._render("account.account_invoices_without_payment", move)
        self.assertTrue(rows)
        grouped = [r for r in rows if r.xpath(".//td[@name='td_oski_line_number_grouped']")]
        self.assertTrue(grouped, "grouped rows must carry the empty number cell")
        for row in grouped:
            self.assertEqual("".join(self._cells(row)[0].itertext()).strip(), "")
        for row in rows:
            self.assertEqual(
                sum(int(c.get("colspan", 1)) for c in self._cells(row)), len(header),
                "row misaligned: %s" % "".join(row.itertext()).strip())

    def test_posted_invoice_render_and_two_moves(self):
        tax = self.company_data["default_tax_sale"]
        move1 = self._invoice(lines=[
            Command.create({"name": "A", "quantity": 1, "price_unit": 10.0,
                            "discount": 5.0, "tax_ids": [Command.set(tax.ids)]}),
            self._product("B", 200),
        ])
        move2 = self._invoice(lines=[self._section("S", 5), self._product("C", 10)])
        (move1 | move2).action_post()
        self.assertEqual(move1.invoice_line_ids.sorted("sequence").mapped("oski_line_number"), [1, 2])
        self.assertEqual(move2.invoice_line_ids.sorted("sequence").mapped("oski_line_number"), [0, 1])
        header, rows = self._render("account.account_invoices_without_payment", move1)
        self.assertEqual(len(rows), 2)
        for row in rows:
            self.assertEqual(len(self._cells(row)), len(header))
        self.assertEqual(
            ["".join(self._cells(r)[0].itertext()).strip() for r in rows], ["1", "2"])
