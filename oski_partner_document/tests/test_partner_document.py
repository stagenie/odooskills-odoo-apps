# -*- coding: utf-8 -*-
import base64
from datetime import timedelta

from freezegun import freeze_time

from odoo import Command, fields
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged("post_install", "-at_install")
class TestPartnerDocument(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["res.lang"]._activate_lang("en_US")
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
        cls.company = cls.env.company
        cls.company_2 = cls.env["res.company"].create({"name": "OPD Company Two"})
        cls.Document = cls.env["oski.partner.document"]
        cls.reminder_type = cls.env.ref("oski_partner_document.mail_activity_type_document_expiry")

        def user(login, groups, companies=None):
            companies = companies or cls.company
            return new_test_user(
                cls.env, login=login, groups=groups,
                company_id=companies[0].id, company_ids=[Command.set(companies.ids)])

        cls.user_a = user("opd_user_a", "base.group_user")
        cls.user_b = user("opd_user_b", "base.group_user")
        cls.manager = user("opd_manager", "base.group_user,base.group_partner_manager")
        cls.user_c2 = user("opd_user_c2", "base.group_user", cls.company_2)
        cls.portal = user("opd_portal", "base.group_portal")

        cls.doc_type = cls.env["oski.partner.document.type"].create({
            "name": "OPD Insurance", "warning_days": 30,
        })
        cls.vendor = cls.env["res.partner"].create({"name": "OPD Vendor", "is_company": True})
        cls.vendor_contact = cls.env["res.partner"].create({
            "name": "OPD Vendor Contact", "parent_id": cls.vendor.id,
        })

    # helpers ------------------------------------------------------------
    def _doc(self, expiry=None, user=None, **vals):
        values = {
            "partner_id": self.vendor.id,
            "type_id": self.doc_type.id,
            "expiry_date": expiry,
        }
        values.update(vals)
        return self.Document.with_user(user or self.user_a).create(values)

    def _reminders(self, doc):
        return self.env["mail.activity"].search([
            ("res_model", "=", "oski.partner.document"),
            ("res_id", "=", doc.id),
            ("activity_type_id", "=", self.reminder_type.id),
        ])

    def _cron(self):
        self.Document.sudo()._cron_expiry_reminders()

    # tests --------------------------------------------------------------
    def test_data_types(self):
        types = self.env["oski.partner.document.type"].search([])
        for xmlid in ("type_company_registration", "type_insurance_certificate",
                      "type_tax_certificate", "type_professional_license"):
            self.assertIn(self.env.ref("oski_partner_document." + xmlid), types)

    def test_state_boundaries(self):
        today = fields.Date.today()
        self.assertEqual(self._doc(today - timedelta(days=1)).state, "expired")
        self.assertEqual(self._doc(today).state, "expiring")
        self.assertEqual(self._doc(today + timedelta(days=30)).state, "expiring")
        self.assertEqual(self._doc(today + timedelta(days=31)).state, "valid")
        self.assertEqual(self._doc(False).state, "no_expiry")

    def test_state_follows_warning_days(self):
        doc = self._doc(fields.Date.today() + timedelta(days=40))
        self.assertEqual(doc.state, "valid")
        self.doc_type.warning_days = 60
        self.assertEqual(doc.state, "expiring")

    def test_cron_recomputes_state_next_days(self):
        today = fields.Date.today()
        doc = self._doc(today + timedelta(days=31))
        self.assertEqual(doc.state, "valid")
        with freeze_time(today + timedelta(days=1)):
            self._cron()
            doc.invalidate_recordset(["state"])
            self.assertEqual(doc.state, "expiring")
        with freeze_time(today + timedelta(days=32)):
            self._cron()
            doc.invalidate_recordset(["state"])
            self.assertEqual(doc.state, "expired")

    def test_cron_creates_one_activity(self):
        today = fields.Date.today()
        doc = self._doc(today + timedelta(days=10))
        far = self._doc(today + timedelta(days=200))
        no_expiry = self._doc(False)
        self._cron()
        self._cron()
        reminders = self._reminders(doc)
        self.assertEqual(len(reminders), 1)
        self.assertEqual(reminders.user_id, self.user_a)
        self.assertEqual(reminders.date_deadline, doc.expiry_date)
        self.assertFalse(self._reminders(far))
        self.assertFalse(self._reminders(no_expiry))
        # done once: no new reminder for the same expiry date
        reminders.action_feedback(feedback="renewal asked")
        self._cron()
        self.assertFalse(self._reminders(doc))
        # renewed with a new expiry inside the window: one new reminder
        doc.with_user(self.user_a).expiry_date = today + timedelta(days=20)
        self._cron()
        self.assertEqual(len(self._reminders(doc)), 1)
        # renewed far away: the open reminder goes away
        doc.with_user(self.user_a).expiry_date = today + timedelta(days=365)
        self.assertFalse(self._reminders(doc))

    def test_archived_no_activity(self):
        today = fields.Date.today()
        archived_doc = self._doc(today + timedelta(days=5))
        archived_doc.action_archive()
        other = self.env["res.partner"].create({"name": "OPD Archived Partner"})
        doc_archived_partner = self._doc(today + timedelta(days=5), partner_id=other.id)
        other.action_archive()
        self._cron()
        self.assertFalse(self._reminders(archived_doc))
        self.assertFalse(self._reminders(doc_archived_partner))

    def test_multi_company(self):
        doc_c1 = self._doc(False)
        doc_c2 = self.Document.with_user(self.user_c2).create({
            "partner_id": self.vendor.id, "type_id": self.doc_type.id,
        })
        self.assertEqual(doc_c1.company_id, self.company)
        self.assertEqual(doc_c2.company_id, self.company_2)
        visible_a = self.Document.with_user(self.user_a).search([("id", "in", (doc_c1 | doc_c2).ids)])
        self.assertEqual(visible_a, doc_c1)
        visible_c2 = self.Document.with_user(self.user_c2).search([("id", "in", (doc_c1 | doc_c2).ids)])
        self.assertEqual(visible_c2, doc_c2)
        with self.assertRaises(AccessError):
            doc_c2.with_user(self.user_a).read(["number"])

    def test_access_responsible_and_manager(self):
        doc = self._doc(False)
        # other internal user: read yes, write no
        self.assertEqual(doc.with_user(self.user_b).read(["number"])[0]["id"], doc.id)
        with self.assertRaises(AccessError):
            doc.with_user(self.user_b).write({"number": "X"})
        with self.assertRaises(AccessError):
            self._doc(False, user=self.user_b, user_id=self.user_a.id)
        # responsible: write yes
        doc.with_user(self.user_a).write({"number": "A-1"})
        # contact manager: everything
        doc.with_user(self.manager).write({"number": "M-1"})
        doc.with_user(self.manager).unlink()
        # document types: managers only
        with self.assertRaises(AccessError):
            self.env["oski.partner.document.type"].with_user(self.user_a).create({"name": "OPD X"})
        self.env["oski.partner.document.type"].with_user(self.manager).create({"name": "OPD Y"})
        # portal: nothing
        with self.assertRaises(AccessError):
            self.Document.with_user(self.portal).search([])

    def test_attachments_follow_document_access(self):
        attachment = self.env["ir.attachment"].with_user(self.user_a).create({
            "name": "certificate.pdf",
            "raw": b"%PDF-1.4 OPD",
            "res_model": "oski.partner.document",
            "res_id": 0,
        })
        doc = self._doc(False, attachment_ids=[Command.set(attachment.ids)])
        self.assertEqual(attachment.res_model, "oski.partner.document")
        self.assertEqual(attachment.res_id, doc.id)
        # colleague of the same company reads the file through the document
        self.assertEqual(attachment.with_user(self.user_b).raw, b"%PDF-1.4 OPD")
        # other company and portal: refused
        with self.assertRaises(AccessError):
            attachment.with_user(self.user_c2).read(["datas"])
        with self.assertRaises(AccessError):
            attachment.with_user(self.portal).read(["datas"])
        self.assertTrue(base64.b64decode(attachment.datas))

    def test_smart_button_count(self):
        self._doc(False)
        self._doc(False, partner_id=self.vendor_contact.id)
        self._doc(False, partner_id=self.vendor_contact.id).action_archive()
        self.assertEqual(self.vendor.oski_document_count, 2)
        self.assertEqual(self.vendor_contact.oski_document_count, 2)
        self.assertEqual(len(self.vendor.oski_document_ids), 1)
        action = self.vendor.action_oski_open_documents()
        self.assertEqual(self.Document.search(action["domain"]).partner_id,
                         self.vendor | self.vendor_contact)
        self.assertEqual(action["context"]["default_partner_id"], self.vendor.id)
