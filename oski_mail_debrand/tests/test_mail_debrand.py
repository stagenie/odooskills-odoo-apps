import re

from odoo.addons.mail.models.mail_mail import _UNFOLLOW_REGEX
from odoo.tests import HttpCase, TransactionCase, tagged

POWERED = "Powered by"
ODOO_LINK = "odoo.com?utm_source"


class TestMailDebrand(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["res.lang"]._activate_lang("en_US")
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
        cls.company = cls.env.company
        cls.company.write({
            "name": "Debrand Test Co",
            "email": "contact@debrand.test",
            "phone": "+33 1 23 45 67 89",
        })
        cls.partner = cls.env["res.partner"].create({"name": "Debrand Partner"})
        cls.message = cls.env["mail.message"].create({
            "model": "res.partner",
            "res_id": cls.partner.id,
            "body": "<p>Hello debrand</p>",
            "message_type": "comment",
        })

    def _render(self, xmlid, **extra):
        values = {
            "lang": "en_US",
            "message": self.message,
            "company": self.company,
            "model_description": "Contact",
            "record_name": "Debrand Partner",
            "subtype": self.env["mail.message.subtype"],
            "has_button_access": False,
            "button_access": {},
            "subtitles": [],
            "is_discussion": True,
            "tracking_values": [],
            "signature": "",
            "email_add_signature": False,
            "email_notification_force_header": True,
            "email_notification_allow_header": True,
            "email_notification_force_footer": True,
            "email_notification_allow_footer": True,
            "preview": "",
        }
        values.update(extra)
        html = self.env["ir.qweb"]._render(xmlid, values, minimal_qcontext=True)
        return str(html)

    def test_notification_layout_no_powered_by(self):
        self.assertTrue(self.company.oski_mail_debrand)
        html = self._render("mail.mail_notification_layout")
        self.assertIn("Hello debrand", html)
        self.assertNotIn(POWERED, html)
        self.assertNotIn(ODOO_LINK, html)

    def test_light_layout_no_powered_by(self):
        html = self._render("mail.mail_notification_light")
        self.assertIn("Hello debrand", html)
        self.assertNotIn(POWERED, html)
        self.assertNotIn(ODOO_LINK, html)

    def test_layouts_keep_unsubscribe(self):
        for xmlid in ("mail.mail_notification_layout", "mail.mail_notification_light"):
            html = self._render(xmlid)
            self.assertIn("Debrand Test Co", html, xmlid)
            self.assertIn("contact@debrand.test", html, xmlid)
            self.assertIn("/mail/unfollow", html, xmlid)
            self.assertIn("Unfollow", html, xmlid)
            self.assertIn('id="mail_unfollow"', html, xmlid)

    def test_layouts_without_unfollow(self):
        # Odoo 18: no show_unfollow flag; mail.mail strips the span for
        # non-followers (mail/models/mail_mail.py:393). Our copy must be stripped too.
        for xmlid in ("mail.mail_notification_layout", "mail.mail_notification_light"):
            html = re.sub(_UNFOLLOW_REGEX, "", self._render(xmlid))
            self.assertNotIn("Unfollow", html, xmlid)
            self.assertNotIn(POWERED, html, xmlid)
            self.assertIn("Debrand Test Co", html, xmlid)

    def test_flag_off_restores(self):
        self.company.oski_mail_debrand = False
        for xmlid in ("mail.mail_notification_layout", "mail.mail_notification_light"):
            html = self._render(xmlid)
            self.assertIn(POWERED, html, xmlid)
            self.assertIn(ODOO_LINK, html, xmlid)
            self.assertIn("/mail/unfollow", html, xmlid)
            self.assertIn("Debrand Test Co", html, xmlid)

    def test_portal_sidebar_template(self):
        values = {"classes": "", "title": "", "entries": "", "res_company": self.company}
        html = str(self.env["ir.qweb"]._render(
            "portal.portal_record_sidebar", values, minimal_qcontext=True))
        self.assertIn("sidebar_content", html)
        self.assertNotIn(POWERED, html)
        self.company.oski_mail_debrand = False
        html = str(self.env["ir.qweb"]._render(
            "portal.portal_record_sidebar", values, minimal_qcontext=True))
        self.assertIn(POWERED, html)

    def test_two_companies_render(self):
        company_b = self.env["res.company"].create({"name": "Company B"})
        company_b.oski_mail_debrand = False
        for xmlid in ("mail.mail_notification_layout", "mail.mail_notification_light"):
            self.company = self.env.company
            html_a = self._render(xmlid)
            self.company = company_b
            html_b = self._render(xmlid)
            self.assertNotIn(POWERED, html_a, xmlid)
            self.assertIn(POWERED, html_b, xmlid)
            self.assertIn("Company B", html_b, xmlid)

    def test_real_message_post_flag_off_keeps_mention(self):
        self.company.oski_mail_debrand = False
        user = self.env["res.users"].create({
            "name": "Debrand Follower Off",
            "login": "debrand_follower_off",
            "email": "follower_off@debrand.test",
            "lang": "en_US",  # the email is rendered in the recipient's language
            "groups_id": [(6, 0, [self.env.ref("base.group_user").id])],
        })
        self.partner.message_subscribe(partner_ids=user.partner_id.ids)
        self.partner.with_user(self.env.ref("base.user_admin")).with_context(
            email_notification_force_footer=True,
            # Odoo 18: notification emails are sent (and auto-deleted) at once
            # unless queued (mail/models/mail_thread.py:3440)
            mail_notify_force_send=False).message_post(
            body="Flag off body",
            message_type="comment",
            subtype_xmlid="mail.mt_comment",
            partner_ids=user.partner_id.ids,
        )
        mail = self.env["mail.mail"].search(
            [("recipient_ids", "in", user.partner_id.ids)], order="id desc", limit=1)
        self.assertIn("Flag off body", mail.body_html)
        self.assertIn("Debrand Test Co", mail.body_html)
        self.assertIn(POWERED, mail.body_html)

    def test_flag_is_per_company(self):
        other = self.env["res.company"].create({"name": "Other Co"})
        self.assertTrue(other.oski_mail_debrand)
        other.oski_mail_debrand = False
        self.assertTrue(self.company.oski_mail_debrand)

    def test_settings_field_writes_company(self):
        settings = self.env["res.config.settings"].create({"oski_mail_debrand": False})
        settings.execute()
        self.assertFalse(self.env.company.oski_mail_debrand)

    def test_real_message_post_email(self):
        # Full path: a posted message becomes a mail.mail built from the layout.
        user = self.env["res.users"].create({
            "name": "Debrand Follower",
            "login": "debrand_follower",
            "email": "follower@debrand.test",
            "lang": "en_US",  # the email is rendered in the recipient's language
            "groups_id": [(6, 0, [self.env.ref("base.group_user").id])],
        })
        self.partner.message_subscribe(partner_ids=user.partner_id.ids)
        self.partner.with_user(self.env.ref("base.user_admin")).with_context(
            email_notification_force_footer=True,
            # Odoo 18: notification emails are sent (and auto-deleted) at once
            # unless queued (mail/models/mail_thread.py:3440)
            mail_notify_force_send=False).message_post(
            body="Real flow body",
            message_type="comment",
            subtype_xmlid="mail.mt_comment",
            partner_ids=user.partner_id.ids,
        )
        mail = self.env["mail.mail"].search(
            [("recipient_ids", "in", user.partner_id.ids)], order="id desc", limit=1)
        self.assertTrue(mail)
        self.assertIn("Real flow body", mail.body_html)
        self.assertIn("Debrand Test Co", mail.body_html)  # footer is displayed
        self.assertNotIn(POWERED, mail.body_html)
        self.assertNotIn(ODOO_LINK, mail.body_html)


@tagged("post_install", "-at_install")
class TestPortalFooter(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["res.lang"]._activate_lang("en_US")
        cls.portal_user = cls.env["res.users"].create({
            "name": "Debrand Portal",
            "login": "debrand_portal",
            "password": "debrand_portal",
            "email": "portal@debrand.test",
            "lang": "en_US",  # the portal page is rendered in the user's language
            "groups_id": [(6, 0, [cls.env.ref("base.group_portal").id])],
        })

    def test_portal_footer(self):
        self.authenticate("debrand_portal", "debrand_portal")
        page = self.url_open("/my").text
        self.assertIn("o_footer", page)
        self.assertNotIn("Powered by", page)
        self.assertNotIn("o_brand_promotion", page)

    def test_portal_footer_flag_off(self):
        self.portal_user.company_id.oski_mail_debrand = False
        self.authenticate("debrand_portal", "debrand_portal")
        page = self.url_open("/my").text
        self.assertIn("Powered by", page)
