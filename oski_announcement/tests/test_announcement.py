from datetime import timedelta

from odoo import fields
from odoo.tests import HttpCase, TransactionCase, new_test_user, tagged


class AnnouncementCase:
    @classmethod
    def _setup_announcement_env(cls):
        cls.env["res.lang"]._activate_lang("en_US")
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
        cls.Announcement = cls.env["oski.announcement"]
        cls.internal = new_test_user(cls.env, login="ann_internal", groups="base.group_user")
        cls.portal = new_test_user(cls.env, login="ann_portal", groups="base.group_portal")
        cls.now = fields.Datetime.now()

    def _create(self, name, **values):
        return self.Announcement.create({"name": name, "body": "<p>Hello</p>", **values})

    def _names(self, user=None):
        user = user or self.internal
        return [a["name"] for a in self.Announcement.with_user(user).get_current_announcements()]


@tagged("post_install", "-at_install", "oski_announcement")
class TestAnnouncement(AnnouncementCase, TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._setup_announcement_env()

    def test_current_only(self):
        self._create("Open")
        self._create("Started", date_start=self.now - timedelta(days=1))
        self._create("Running", date_start=self.now - timedelta(days=1), date_end=self.now + timedelta(days=1))
        self._create("Future", date_start=self.now + timedelta(days=1))
        self._create("Expired", date_end=self.now - timedelta(days=1))
        self._create("Archived", active=False)
        self.assertCountEqual(self._names(), ["Open", "Started", "Running"])

    def test_group_targeting(self):
        group = self.env.ref("base.group_system")
        self._create("Everyone")
        self._create("Admins only", group_ids=[(6, 0, group.ids)])
        self.assertEqual(self._names(), ["Everyone"])
        admin = new_test_user(self.env, login="ann_admin", groups="base.group_system")
        self.assertCountEqual(self._names(admin), ["Everyone", "Admins only"])

    def test_company_targeting(self):
        other = self.env["res.company"].create({"name": "Other Co ANN"})
        self._create("All companies")
        self._create("Other only", company_ids=[(6, 0, other.ids)])
        self._create("Main only", company_ids=[(6, 0, self.internal.company_id.ids)])
        self.assertCountEqual(self._names(), ["All companies", "Main only"])
        self.internal.company_ids = [(4, other.id)]
        user = self.internal.with_company(other)
        names = [a["name"] for a in self.Announcement.with_user(user).with_company(other).get_current_announcements()]
        self.assertCountEqual(names, ["All companies", "Other only"])

    def test_portal_user_gets_nothing(self):
        self._create("Everyone")
        self.assertEqual(self._names(self.portal), [])
        self.assertEqual(self._names(), ["Everyone"])

    def test_public_user_gets_nothing(self):
        self._create("Everyone")
        public = self.env.ref("base.public_user")
        self.assertEqual(self._names(public), [])

    def test_body_sanitized(self):
        record = self._create("XSS", body='<p>ok</p><script>alert(1)</script><img src=x onerror="alert(2)">')
        self.assertNotIn("script", record.body)
        self.assertNotIn("onerror", record.body)
        self.assertIn("ok", record.body)
        data = self.Announcement.with_user(self.internal).get_current_announcements()[0]
        self.assertNotIn("<script", data["body"])

    def test_most_recent_first(self):
        first = self._create("First")
        second = self._create("Second")
        self.env.cr.execute(
            "UPDATE oski_announcement SET create_date = create_date - interval '1 day' WHERE id = %s", [first.id])
        first.invalidate_recordset()
        self.assertEqual(self._names(), ["Second", "First"])
        self.assertTrue(second)

    def test_payload_and_write_date(self):
        record = self._create("Warn", color="warning")
        data = self.Announcement.with_user(self.internal).get_current_announcements()[0]
        self.assertEqual(set(data), {"id", "name", "body", "color", "write_date"})
        self.assertEqual(data["id"], record.id)
        self.assertEqual(data["color"], "warning")
        before = data["write_date"]
        self.env.cr.execute(
            "UPDATE oski_announcement SET write_date = write_date + interval '1 minute' WHERE id = %s", [record.id])
        record.invalidate_recordset()
        after = self.Announcement.with_user(self.internal).get_current_announcements()[0]["write_date"]
        self.assertNotEqual(before, after)

    def test_access_rights(self):
        record = self._create("Secret")
        self.assertTrue(record.with_user(self.env.ref("base.user_admin")).read(["name"]))
        with self.assertRaises(Exception):
            record.with_user(self.internal).read(["name"])
        with self.assertRaises(Exception):
            self.Announcement.with_user(self.internal).create({"name": "x", "body": "x"})

    def test_dates_order_constraint(self):
        with self.assertRaises(Exception):
            self._create("Bad", date_start=self.now, date_end=self.now - timedelta(days=1))


@tagged("post_install", "-at_install", "oski_announcement")
class TestAnnouncementTour(AnnouncementCase, HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._setup_announcement_env()

    def test_banner_tour(self):
        self._create("Tour banner")
        self.start_tour("/odoo", "oski_announcement_banner", login="admin")

    def test_no_announcement_no_banner(self):
        self.start_tour("/odoo", "oski_announcement_banner_absent", login="admin")
