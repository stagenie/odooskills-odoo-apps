# -*- coding: utf-8 -*-
import re

from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, new_test_user, tagged

GENERAL = re.compile(r"^ART\d{5}$")


@tagged("post_install", "-at_install")
class TestProductCodeSequence(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["res.lang"]._activate_lang("en_US")
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
        cls.company = cls.env.company
        cls.Product = cls.env["product.product"]
        cls.Template = cls.env["product.template"]
        cls.Category = cls.env["product.category"]
        cls.Sequence = cls.env["ir.sequence"]
        cls.root_categ = cls.Category.create({"name": "OPC Root"})

    def _sequence(self, prefix, **vals):
        return self.Sequence.create(dict({
            "name": "OPC %s" % prefix, "prefix": prefix, "padding": 3,
            "number_next": 1, "number_increment": 1,
        }, **vals))

    def test_product_gets_code(self):
        product = self.Product.create({"name": "OPC Plain", "categ_id": self.root_categ.id})
        self.assertRegex(product.default_code, GENERAL)
        self.assertEqual(product.product_tmpl_id.default_code, product.default_code)
        template = self.Template.create({"name": "OPC Template", "categ_id": self.root_categ.id})
        self.assertEqual(len(template.product_variant_ids), 1)
        self.assertRegex(template.product_variant_ids.default_code, GENERAL)
        self.assertEqual(template.default_code, template.product_variant_ids.default_code)
        self.assertNotEqual(template.default_code, product.default_code)

    def test_typed_code_kept(self):
        product = self.Product.create({"name": "OPC Typed", "default_code": "MYREF-1"})
        self.assertEqual(product.default_code, "MYREF-1")
        template = self.Template.create({"name": "OPC Typed Tmpl", "default_code": "MYREF-2"})
        self.assertEqual(template.default_code, "MYREF-2")
        self.assertEqual(template.product_variant_ids.default_code, "MYREF-2")
        # a later write of an empty code is the user's choice: not refilled
        product.default_code = False
        self.assertFalse(product.default_code)

    def test_variants_distinct_codes(self):
        attribute = self.env["product.attribute"].create({
            "name": "OPC Size",
            "value_ids": [Command.create({"name": n}) for n in ("S", "M", "L")],
        })
        template = self.Template.create({
            "name": "OPC Shirt",
            "categ_id": self.root_categ.id,
            "attribute_line_ids": [Command.create({
                "attribute_id": attribute.id,
                "value_ids": [Command.set(attribute.value_ids.ids)],
            })],
        })
        variants = template.product_variant_ids
        self.assertEqual(len(variants), 3)
        codes = variants.mapped("default_code")
        self.assertTrue(all(c and GENERAL.match(c) for c in codes), codes)
        self.assertEqual(len(set(codes)), 3)
        self.assertFalse(template.default_code)
        # a value added later: only the new variant gets a code, the others keep theirs
        new_value = self.env["product.attribute.value"].create(
            {"name": "XL", "attribute_id": attribute.id})
        template.attribute_line_ids.value_ids = [Command.link(new_value.id)]
        self.assertEqual(len(template.product_variant_ids), 4)
        self.assertEqual(variants.mapped("default_code"), codes)
        new_variant = template.product_variant_ids - variants
        self.assertRegex(new_variant.default_code, GENERAL)
        self.assertNotIn(new_variant.default_code, codes)

    def test_category_sequence(self):
        seq = self._sequence("CAT-")
        categ = self.Category.create({"name": "OPC Cat", "oski_code_sequence_id": seq.id})
        p1 = self.Product.create({"name": "OPC C1", "categ_id": categ.id})
        p2 = self.Template.create({"name": "OPC C2", "categ_id": categ.id})
        self.assertEqual(p1.default_code, "CAT-001")
        self.assertEqual(p2.default_code, "CAT-002")

    def test_parent_category_sequence(self):
        seq = self._sequence("PAR-")
        parent = self.Category.create({"name": "OPC Parent", "oski_code_sequence_id": seq.id})
        child = self.Category.create({"name": "OPC Child", "parent_id": parent.id})
        grandchild = self.Category.create({"name": "OPC Grandchild", "parent_id": child.id})
        self.assertEqual(grandchild._oski_code_sequence(), seq)
        product = self.Product.create({"name": "OPC GC", "categ_id": grandchild.id})
        self.assertEqual(product.default_code, "PAR-001")
        # a closer sequence wins over the parent one
        child.oski_code_sequence_id = self._sequence("CHI-")
        product = self.Product.create({"name": "OPC GC2", "categ_id": grandchild.id})
        self.assertEqual(product.default_code, "CHI-001")
        # no sequence anywhere in the chain: the general one
        lonely = self.Category.create({"name": "OPC Lonely", "parent_id": self.root_categ.id})
        self.assertFalse(lonely._oski_code_sequence())
        product = self.Product.create({"name": "OPC L", "categ_id": lonely.id})
        self.assertRegex(product.default_code, GENERAL)

    def test_copy_new_code(self):
        # browse again: records returned by product.product.create() carry the
        # core context create_product_product=False, which makes copy() of the
        # same records create no variant (core behaviour, not the UI case)
        product = self.Product.create({"name": "OPC Orig", "categ_id": self.root_categ.id})
        product = self.Product.browse(product.id)
        copy = product.copy()
        self.assertEqual(len(copy), 1)
        self.assertRegex(copy.default_code, GENERAL)
        self.assertNotEqual(copy.default_code, product.default_code)
        typed = self.Product.create({"name": "OPC Orig Typed", "default_code": "TYPED-9"})
        copy = self.Product.browse(typed.id).copy()
        self.assertEqual(len(copy), 1)
        self.assertRegex(copy.default_code, GENERAL)
        template = self.Template.create({"name": "OPC Orig Tmpl"})
        tcopy = template.copy()
        self.assertRegex(tcopy.default_code, GENERAL)
        self.assertNotEqual(tcopy.default_code, template.default_code)
        self.assertEqual(tcopy.product_variant_ids.default_code, tcopy.default_code)
        # a code given explicitly to the copy is kept
        self.assertEqual(template.copy({"default_code": "GIVEN-1"}).default_code, "GIVEN-1")

    def test_assign_existing(self):
        products = self.Product.with_context(oski_skip_code=True).create([
            {"name": "OPC Old 1"}, {"name": "OPC Old 2"},
        ])
        products.default_code = False
        kept = self.Product.create({"name": "OPC Old 3", "default_code": "KEEP-1"})
        self.assertEqual(products.mapped("default_code"), [False, False])
        (products | kept).action_oski_assign_code()
        self.assertTrue(all(GENERAL.match(c) for c in products.mapped("default_code")))
        self.assertNotEqual(products[0].default_code, products[1].default_code)
        self.assertEqual(kept.default_code, "KEEP-1")
        # from the template list
        template = self.Template.with_context(oski_skip_code=True).create({"name": "OPC Old T"})
        template.default_code = False
        self.assertFalse(template.default_code)
        template.action_oski_assign_code()
        self.assertRegex(template.default_code, GENERAL)
        # nothing left to number: no error
        template.action_oski_assign_code()

    def test_multi_company_sequence(self):
        company_b = self.env["res.company"].create({"name": "OPC Company B"})
        self._sequence("B-", code="oski.product.code", company_id=company_b.id)
        # product owned by company B
        p_b = self.Product.create({"name": "OPC B", "company_id": company_b.id})
        self.assertEqual(p_b.default_code, "B-001")
        # shared product created while working in company B
        p_shared = self.Product.with_company(company_b).create({"name": "OPC Shared"})
        self.assertFalse(p_shared.company_id)
        self.assertEqual(p_shared.default_code, "B-002")
        # company A has no own sequence: the shared one
        p_a = self.Product.create({"name": "OPC A", "company_id": self.company.id})
        self.assertRegex(p_a.default_code, GENERAL)
        # a user of company B never draws from company A's sequence
        seq_a = self._sequence("A-", code="oski.product.code", company_id=self.company.id)
        user_b = new_test_user(
            self.env, login="opc_user_b", groups="base.group_user,product.group_product_manager",
            company_id=company_b.id, company_ids=[Command.set(company_b.ids)])
        p_ub = self.Product.with_user(user_b).create({"name": "OPC UB"})
        self.assertEqual(p_ub.default_code, "B-003")
        self.assertEqual(seq_a.number_next_actual, 1)

    def test_category_sequence_other_company_skipped(self):
        company_b = self.env["res.company"].create({"name": "OPC Company B2"})
        seq_a = self._sequence("CA-", company_id=self.company.id)
        seq_shared = self._sequence("SH-", company_id=False)
        parent = self.Category.create({"name": "OPC P shared", "oski_code_sequence_id": seq_shared.id})
        categ = self.Category.create({
            "name": "OPC Cat A", "parent_id": parent.id, "oski_code_sequence_id": seq_a.id})
        self.assertEqual(categ._oski_code_sequence(self.company), seq_a)
        self.assertEqual(categ._oski_code_sequence(company_b), seq_shared)
        # product of company B: A's sequence skipped, the parent (shared) one used
        p_b = self.Product.create({"name": "OPC CB", "categ_id": categ.id, "company_id": company_b.id})
        self.assertEqual(p_b.default_code, "SH-001")
        # shared product created while working in company B: same
        p_sh = self.Product.with_company(company_b).create({"name": "OPC CB2", "categ_id": categ.id})
        self.assertEqual(p_sh.default_code, "SH-002")
        self.assertEqual(seq_a.number_next_actual, 1)
        # no usable sequence in the chain: the general one (B has none: the shared one)
        lone = self.Category.create({"name": "OPC Cat A only", "oski_code_sequence_id": seq_a.id})
        p_b2 = self.Product.create({"name": "OPC CB3", "categ_id": lone.id, "company_id": company_b.id})
        self.assertRegex(p_b2.default_code, GENERAL)
        self.assertEqual(seq_a.number_next_actual, 1)
        # company A product: A's sequence
        p_a = self.Product.create({"name": "OPC CA", "categ_id": categ.id, "company_id": self.company.id})
        self.assertEqual(p_a.default_code, "CA-001")

    def test_name_create(self):
        product_id, _name = self.Product.name_create("OPC Quick Variant")
        self.assertRegex(self.Product.browse(product_id).default_code, GENERAL)
        template_id, _name = self.Template.name_create("OPC Quick Template")
        self.assertRegex(self.Template.browse(template_id).default_code, GENERAL)

    def test_import_load(self):
        result = self.Template.load(
            ["name", "default_code"],
            [["OPC Imp T1", "IMP-T1"], ["OPC Imp T2", ""]])
        self.assertFalse(result["messages"], result["messages"])
        t1, t2 = self.Template.browse(result["ids"])
        self.assertEqual(t1.default_code, "IMP-T1")
        self.assertEqual(t1.product_variant_ids.default_code, "IMP-T1")
        self.assertRegex(t2.default_code, GENERAL)
        result = self.Product.load(
            ["name", "default_code"],
            [["OPC Imp P1", "IMP-P1"], ["OPC Imp P2", ""]])
        self.assertFalse(result["messages"], result["messages"])
        p1, p2 = self.Product.browse(result["ids"])
        self.assertEqual(p1.default_code, "IMP-P1")
        self.assertRegex(p2.default_code, GENERAL)

    def test_skip_context_not_kept_on_records(self):
        template = self.Template.with_context(oski_skip_code=True).create({"name": "OPC Skip"})
        self.assertFalse(template.default_code)
        self.assertFalse(template.env.context.get("oski_skip_code"))
        product = self.Product.with_context(oski_skip_code=True).create({"name": "OPC Skip P"})
        self.assertFalse(product.default_code)
        self.assertFalse(product.env.context.get("oski_skip_code"))
        # variants added later on those records are numbered
        attribute = self.env["product.attribute"].create({
            "name": "OPC Colour",
            "value_ids": [Command.create({"name": n}) for n in ("Red", "Blue")],
        })
        template.attribute_line_ids = [Command.create({
            "attribute_id": attribute.id, "value_ids": [Command.set(attribute.value_ids.ids)]})]
        new_variants = template.product_variant_ids
        self.assertEqual(len(new_variants), 2)
        self.assertTrue(all(c and GENERAL.match(c) for c in new_variants.mapped("default_code")))

    def test_duplicate_filter(self):
        company_b = self.env["res.company"].create({"name": "OPC Company B3"})
        d1 = self.Product.create({"name": "OPC Dup 1", "default_code": "DUP-1"})
        d2 = self.Product.create({"name": "OPC Dup 2", "default_code": "DUP-1"})
        single = self.Product.create({"name": "OPC Single", "default_code": "ONE-1"})
        # duplicate of a company B product only: invisible to a company A user
        x_a = self.Product.create({"name": "OPC X A", "default_code": "XCO-1", "company_id": self.company.id})
        self.Product.create({"name": "OPC X B", "default_code": "XCO-1", "company_id": company_b.id})
        dup = self.Product.search([("oski_code_duplicate", "=", True)])
        self.assertIn(d1, dup)
        self.assertIn(d2, dup)
        self.assertNotIn(single, dup)
        self.assertTrue(d1.oski_code_duplicate)
        self.assertFalse(single.oski_code_duplicate)
        not_dup = self.Product.search([("oski_code_duplicate", "!=", True)])
        self.assertIn(single, not_dup)
        self.assertNotIn(d1, not_dup)
        tdup = self.Template.search([("oski_code_duplicate", "=", True)])
        self.assertIn(d1.product_tmpl_id, tdup)
        self.assertNotIn(single.product_tmpl_id, tdup)
        self.assertTrue(d1.product_tmpl_id.oski_code_duplicate)
        user_a = new_test_user(
            self.env, login="opc_dup_a", groups="base.group_user",
            company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        P = self.Product.with_user(user_a)
        dup_a = P.search([("oski_code_duplicate", "=", True)])
        self.assertIn(d1, dup_a)
        self.assertNotIn(x_a, dup_a)
        self.assertFalse(P.browse(x_a.id).oski_code_duplicate)
        # the superuser sees both companies: XCO-1 is a duplicate there
        self.assertTrue(x_a.oski_code_duplicate)
        # 18: an unsupported operator raises (19 returns NotImplemented)
        with self.assertRaises(UserError):
            self.Product._search_oski_code_duplicate("ilike", "x")
        with self.assertRaises(UserError):
            self.Template._search_oski_code_duplicate("ilike", "x")

    def test_sequence_deleted_category_falls_back(self):
        # Deleting a category sequence (or uninstalling the module while its general
        # sequence is set on a category) empties the category field: no FK error.
        categ = self.Category.create({"name": "OPC Deleted Seq", "parent_id": self.root_categ.id})
        seq = self._sequence("DEL-")
        categ.oski_code_sequence_id = seq
        general = self.env.ref("oski_product_code_sequence.seq_oski_product_code")
        self.root_categ.oski_code_sequence_id = general
        seq.unlink()
        general.unlink()
        self.env.invalidate_all()
        self.assertFalse(categ.oski_code_sequence_id)
        self.assertFalse(self.root_categ.oski_code_sequence_id)
