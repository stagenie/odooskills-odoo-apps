# -*- coding: utf-8 -*-
from datetime import timedelta
from unittest.mock import patch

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
        # Odoo 20: is_company is computed and read-only (odoo/addons/base/models/res_partner.py:366,955)
        cls.vendor = cls.env["res.partner"].create({"name": "OPD Vendor"})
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
        # responsible: no delete (contact managers only)
        with self.assertRaises(AccessError):
            doc.with_user(self.user_a).unlink()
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
        # Odoo 20: raw is a BinaryValue (odoo/addons/base/models/ir_attachment.py:378-384), its bytes are .content
        self.assertEqual(attachment.with_user(self.user_b).raw.content, b"%PDF-1.4 OPD")
        # other company and portal: refused
        with self.assertRaises(AccessError):
            attachment.with_user(self.user_c2).read(["raw"])
        with self.assertRaises(AccessError):
            attachment.with_user(self.portal).read(["raw"])
        self.assertEqual(attachment.raw.content, b"%PDF-1.4 OPD")

    # fix round 1 ---------------------------------------------------------
    def _manager_c2(self):
        return new_test_user(
            self.env, login="opd_manager_c2", groups="base.group_user,base.group_partner_manager",
            company_id=self.company_2.id, company_ids=[Command.set(self.company_2.ids)])

    def test_reminder_archived_responsible_falls_back_to_manager(self):
        doc = self._doc(fields.Date.today() + timedelta(days=5))
        self.user_a.action_archive()
        self._cron()
        reminders = self._reminders(doc)
        self.assertEqual(len(reminders), 1)
        self.assertTrue(reminders.user_id.active)
        self.assertTrue(reminders.user_id.has_group("base.group_partner_manager"))
        self.assertIn(doc.company_id, reminders.user_id.company_ids)

    def test_reminder_responsible_left_company_falls_back(self):
        doc = self.Document.with_user(self.user_c2).create({
            "partner_id": self.vendor.id, "type_id": self.doc_type.id,
            "expiry_date": fields.Date.today() + timedelta(days=5),
        })
        manager_c2 = self._manager_c2()
        # the responsible leaves company 2
        self.user_c2.write({"company_ids": [Command.set(self.company.ids)], "company_id": self.company.id})
        self._cron()
        reminders = self._reminders(doc)
        self.assertEqual(reminders.user_id, manager_c2)

    def test_reminder_no_eligible_user_logs_warning(self):
        doc = self.Document.with_user(self.user_c2).create({
            "partner_id": self.vendor.id, "type_id": self.doc_type.id,
            "expiry_date": fields.Date.today() + timedelta(days=5),
        })
        # no contact manager in company 2, and the responsible is archived
        managers = self.env.ref("base.group_partner_manager").all_user_ids.filtered(
            lambda u: self.company_2 in u.company_ids)
        managers.write({"company_ids": [Command.unlink(self.company_2.id)]})
        self.user_c2.action_archive()
        with self.assertLogs("odoo.addons.oski_partner_document.models.oski_partner_document",
                             level="WARNING") as logs:
            self._cron()
        self.assertFalse(self._reminders(doc))
        self.assertIn(str(doc.id), "\n".join(logs.output))
        self.assertFalse(doc.oski_reminder_expiry)

    def test_reminder_no_assignment_email(self):
        doc = self._doc(fields.Date.today() + timedelta(days=5))
        self.env.flush_all()
        before = self.env["mail.mail"].sudo().search_count([])
        self._cron()
        self.assertEqual(len(self._reminders(doc)), 1)
        self.assertEqual(self.env["mail.mail"].sudo().search_count([]), before)

    def test_expired_renewed_becomes_valid(self):
        doc = self._doc(fields.Date.today() - timedelta(days=3))
        self._cron()
        self.assertEqual(doc.state, "expired")
        doc.with_user(self.user_a).expiry_date = fields.Date.today() + timedelta(days=400)
        self.assertEqual(doc.state, "valid")
        self._cron()
        doc.invalidate_recordset(["state"])
        self.assertEqual(doc.state, "valid")

    def test_cron_skips_expired_documents(self):
        expired = self._doc(fields.Date.today() - timedelta(days=3))
        live = self._doc(fields.Date.today() + timedelta(days=100))
        self.env.flush_all()
        seen = []
        Document = type(self.Document)
        original = Document._compute_state

        def spy(records):
            seen.extend(records.ids)
            return original(records)

        with patch.object(Document, "_compute_state", spy):
            self._cron()
        self.assertIn(live.id, seen)
        self.assertNotIn(expired.id, seen)

    def test_other_user_cannot_bind_upload(self):
        attachment = self.env["ir.attachment"].with_user(self.user_a).create({
            "name": "a.pdf", "raw": b"A", "res_model": "oski.partner.document", "res_id": 0,
        })
        with self.assertRaises(AccessError):
            self._doc(False, user=self.user_b, attachment_ids=[Command.set(attachment.ids)])
        attachment.invalidate_recordset()
        self.assertFalse(attachment.res_id)

    def test_can_edit_flag(self):
        doc = self._doc(False)
        self.assertTrue(doc.with_user(self.user_a).oski_can_edit)
        self.assertFalse(doc.with_user(self.user_b).oski_can_edit)
        self.assertTrue(doc.with_user(self.manager).oski_can_edit)
        self.assertTrue(self.Document.with_user(self.user_b).new({}).oski_can_edit)

    def test_empty_expiry_keeps_marker(self):
        doc = self._doc(fields.Date.today() + timedelta(days=5))
        self._cron()
        self.assertTrue(doc.oski_reminder_expiry)
        doc.with_user(self.user_a).write({"expiry_date": doc.expiry_date})
        self.assertTrue(doc.oski_reminder_expiry)
        nodate = self._doc(False)
        nodate.sudo().write({"oski_reminder_expiry": fields.Date.today()})
        nodate.with_user(self.user_a).write({"expiry_date": False})
        self.assertTrue(nodate.oski_reminder_expiry)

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
