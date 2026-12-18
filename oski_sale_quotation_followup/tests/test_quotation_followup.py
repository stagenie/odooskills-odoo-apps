from datetime import timedelta

from odoo import fields
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestQuotationFollowup(TransactionCase):
    """The scheduled action is called directly: the rule is under test, not
    the scheduler."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
        cls.company = cls.env.company
        cls.customer = cls.env["res.partner"].create({
            "name": "Followup Customer", "email": "customer@example.com",
            "lang": "en_US"})
        cls.product = cls.env["product.product"].create({
            "name": "Followup Product", "list_price": 100.0, "type": "consu"})
        cls.today = fields.Date.context_today(cls.env["sale.order"])
        cls.Step = cls.env["oski.quotation.followup.step"]
        cls.steps = cls.Step.search([("company_id", "=", False)])
        cls.seed_steps = cls.steps

    def _order(self, days_ago=0, partner=None, company=None, **values):
        order = self.env["sale.order"].create(dict({
            "partner_id": (partner or self.customer).id,
            "company_id": (company or self.company).id,
            "order_line": [(0, 0, {
                "product_id": self.product.id, "product_uom_qty": 1})],
        }, **values))
        order.action_quotation_sent()
        order.oski_sent_date = fields.Datetime.now() - timedelta(days=days_ago)
        return order

    def _run(self):
        return self.env["sale.order"]._oski_cron_followup()

    def _followups(self, order):
        return order.message_ids.filtered(
            lambda m: m.subject and "Following up" in m.subject)

    def _customer_message(self, order):
        return order.message_post(
            body="We accept", author_id=self.customer.id,
            message_type="comment", subtype_xmlid="mail.mt_comment")

    def test_seed_steps_exist(self):
        self.assertEqual(
            sorted(self.seed_steps.mapped("days_after_sent")), [3, 7])

    def test_first_step_after_3_days(self):
        early = self._order(days_ago=2)
        due = self._order(days_ago=3)
        self._run()
        self.assertFalse(self._followups(early))
        self.assertEqual(len(self._followups(due)), 1)
        self.assertEqual(due.oski_followup_level, 1)
        self.assertEqual(due.oski_last_followup_date, self.today)
        message = self._followups(due)
        self.assertEqual(message.partner_ids, self.customer)
        self.assertEqual(message.message_type, "comment")
        self.assertEqual(
            message.subtype_id, self.env.ref("mail.mt_comment"))
        # In 18 the email is sent at once and the mail.mail is auto-deleted:
        # the notification is what proves the customer was mailed.
        notification = message.notification_ids
        self.assertEqual(notification.res_partner_id, self.customer)
        self.assertEqual(notification.notification_type, "email")
        self.assertEqual(early.oski_followup_level, 0)

    def test_second_step_after_7_days(self):
        order = self._order(days_ago=7)
        self._run()
        self.assertEqual(order.oski_followup_level, 1)
        order.oski_last_followup_date = self.today - timedelta(days=1)
        self._run()
        self.assertEqual(order.oski_followup_level, 2)
        self.assertEqual(len(self._followups(order)), 2)
        order.oski_last_followup_date = self.today - timedelta(days=1)
        self._run()
        self.assertEqual(order.oski_followup_level, 2)
        self.assertEqual(len(self._followups(order)), 2)

    def test_second_step_not_before_7_days(self):
        order = self._order(days_ago=5)
        self._run()
        order.oski_last_followup_date = self.today - timedelta(days=1)
        self._run()
        self.assertEqual(order.oski_followup_level, 1)

    def test_no_double_same_day(self):
        order = self._order(days_ago=10)
        self._run()
        self._run()
        self.assertEqual(order.oski_followup_level, 1)
        self.assertEqual(len(self._followups(order)), 1)

    def test_message_carries_portal_link(self):
        order = self._order(days_ago=3)
        self._run()
        self.assertIn("/my/orders/%s" % order.id, self._followups(order).body)

    def test_stops_when_confirmed_cancelled_expired(self):
        confirmed = self._order(days_ago=5)
        confirmed.action_confirm()
        cancelled = self._order(days_ago=5)
        cancelled._action_cancel()
        expired = self._order(
            days_ago=5, validity_date=self.today - timedelta(days=1))
        draft = self._order(days_ago=5)
        draft.action_draft()
        control = self._order(days_ago=5)
        self.assertEqual(expired.state, "sent")
        self._run()
        for order in (confirmed, cancelled, expired, draft):
            self.assertFalse(self._followups(order), order.state)
        self.assertEqual(len(self._followups(control)), 1)

    def test_stops_when_customer_replied(self):
        order = self._order(days_ago=5)
        self._customer_message(order)
        control = self._order(days_ago=5)
        self._run()
        self.assertFalse(self._followups(order))
        self.assertEqual(len(self._followups(control)), 1)

    def test_internal_message_does_not_stop(self):
        order = self._order(days_ago=5)
        order.message_post(body="Internal", message_type="comment",
                           subtype_xmlid="mail.mt_comment")
        order.message_post(body="Note", subtype_xmlid="mail.mt_note")
        self._run()
        self.assertEqual(len(self._followups(order)), 1)

    def test_reply_before_send_does_not_stop(self):
        order = self._order(days_ago=0)
        self._customer_message(order)
        order.oski_sent_date = fields.Datetime.now() - timedelta(days=5)
        order.message_ids.filtered(
            lambda m: m.author_id == self.customer).date = (
                fields.Datetime.now() - timedelta(days=9))
        self._run()
        self.assertEqual(len(self._followups(order)), 1)

    def test_no_followup_flag(self):
        order = self._order(days_ago=5, oski_no_followup=True)
        control = self._order(days_ago=5)
        self._run()
        self.assertFalse(self._followups(order))
        self.assertEqual(len(self._followups(control)), 1)
        self.assertFalse(order.copy().oski_no_followup)

    def test_resend_resets_level(self):
        order = self._order(days_ago=5)
        self._run()
        self.assertEqual(order.oski_followup_level, 1)
        order.with_context(mark_so_as_sent=True).message_post(
            body="Quotation again", message_type="comment",
            subtype_xmlid="mail.mt_comment")
        self.assertEqual(order.oski_followup_level, 0)
        self.assertFalse(order.oski_last_followup_date)
        self.assertLess(
            abs((fields.Datetime.now() - order.oski_sent_date).total_seconds()), 60)
        self._run()
        self.assertEqual(len(self._followups(order)), 1)

    def test_followup_message_does_not_reset(self):
        order = self._order(days_ago=5)
        sent = order.oski_sent_date
        self._run()
        self.assertEqual(order.oski_sent_date, sent)

    def test_sent_date_set_when_sent(self):
        order = self.env["sale.order"].create({
            "partner_id": self.customer.id,
            "order_line": [(0, 0, {
                "product_id": self.product.id, "product_uom_qty": 1})]})
        self.assertFalse(order.oski_sent_date)
        order.action_quotation_sent()
        self.assertTrue(order.oski_sent_date)
        stamp = order.oski_sent_date
        order.write({"note": "unrelated"})
        self.assertEqual(order.oski_sent_date, stamp)

    def test_company_steps_only(self):
        other = self.env["res.company"].create({"name": "Other Followup Co"})
        template = self.seed_steps[:1].mail_template_id.copy({
            "subject": "Following up other company"})
        self.seed_steps.write({"company_id": self.company.id})
        self.Step.create({
            "name": "Other", "days_after_sent": 1, "sequence": 1,
            "mail_template_id": template.id, "company_id": other.id})
        mine = self._order(days_ago=3)
        theirs = self._order(days_ago=3, company=other)
        self._run()
        self.assertEqual(len(self._followups(mine)), 1)
        self.assertEqual(len(self._followups(theirs)), 1)
        self.assertIn("other company", self._followups(theirs).subject)
        self.assertNotIn("other company", self._followups(mine).subject)

    def test_partner_without_email(self):
        nobody = self.env["res.partner"].create({"name": "No Mail", "lang": "en_US"})
        order = self._order(days_ago=5, partner=nobody)
        self._run()
        self._run()
        self.assertFalse(self._followups(order))
        self.assertEqual(order.oski_followup_level, 0)
        notes = order.message_ids.filtered(
            lambda m: "no email" in (m.body or "").lower())
        self.assertEqual(len(notes), 1)
        nobody.email = "now@example.com"
        self._run()
        self.assertEqual(len(self._followups(order)), 1)

    def test_one_failure_does_not_abort(self):
        bad = self._order(days_ago=5)
        good = self._order(days_ago=5)
        original = type(bad)._oski_send_followup

        def flaky(order, step):
            if order == bad:
                raise ValueError("boom")
            return original(order, step)

        with self.assertLogs("odoo.addons.oski_sale_quotation_followup", "ERROR"):
            from unittest.mock import patch
            with patch.object(type(bad), "_oski_send_followup", flaky):
                self._run()
        self.assertEqual(good.oski_followup_level, 1)
        self.assertEqual(bad.oski_followup_level, 0)

    def test_step_days_must_be_positive(self):
        from odoo.exceptions import ValidationError
        from odoo.tools import mute_logger
        with self.assertRaises(ValidationError), self.cr.savepoint(), \
                mute_logger("odoo.sql_db"):
            self.Step.create({
                "name": "Bad", "days_after_sent": 0,
                "mail_template_id": self.seed_steps[:1].mail_template_id.id})

    def test_no_salesperson_both_steps_sent(self):
        # without salesperson the email leaves from the company address: the
        # module's own follow-up must not count as a customer reply
        self.company.email = "sales@oski-company.example"
        order = self._order(days_ago=7, user_id=False)
        self.assertFalse(order.user_id)
        self._run()
        self.assertEqual(order.oski_followup_level, 1)
        order.oski_last_followup_date = self.today - timedelta(days=1)
        self._run()
        self.assertEqual(order.oski_followup_level, 2)
        self.assertEqual(len(self._followups(order)), 2)

    def test_reply_from_customer_colleague_stops(self):
        firm = self.env["res.partner"].create({
            "name": "Followup Firm", "is_company": True,
            "email": "firm@example.com", "lang": "en_US"})
        buyer = self.env["res.partner"].create({
            "name": "Followup Buyer", "parent_id": firm.id,
            "email": "buyer@example.com", "lang": "en_US"})
        colleague = self.env["res.partner"].create({
            "name": "Followup Colleague", "parent_id": firm.id,
            "email": "colleague@example.com", "lang": "en_US"})
        stranger = self.env["res.partner"].create({
            "name": "Followup Stranger", "email": "stranger@example.com"})
        order = self._order(days_ago=5, partner=buyer)
        order.message_post(body="Seen", author_id=colleague.id,
                           message_type="comment", subtype_xmlid="mail.mt_comment")
        other = self._order(days_ago=5, partner=buyer)
        other.message_post(body="Spam", author_id=stranger.id,
                           message_type="comment", subtype_xmlid="mail.mt_comment")
        self._run()
        self.assertFalse(self._followups(order))
        self.assertEqual(len(self._followups(other)), 1)

    def test_incoming_email_stops(self):
        order = self._order(days_ago=5)
        order.message_post(body="Answer from another address",
                           email_from="someone@elsewhere.example",
                           author_id=False, message_type="email",
                           subtype_xmlid="mail.mt_comment")
        self._run()
        self.assertFalse(self._followups(order))

    def test_to_follow_up_filter(self):
        running = self._order(days_ago=1)
        expired = self._order(
            days_ago=1, validity_date=self.today - timedelta(days=1))
        flagged = self._order(days_ago=1, oski_no_followup=True)
        done = self._order(days_ago=1)
        done.oski_followup_level = len(self.seed_steps)
        draft = self.env["sale.order"].create({
            "partner_id": self.customer.id,
            "order_line": [(0, 0, {
                "product_id": self.product.id, "product_uom_qty": 1})]})
        orders = running | expired | flagged | done | draft
        found = self.env["sale.order"].search(
            [("id", "in", orders.ids), ("oski_followup_pending", "=", True)])
        self.assertEqual(found, running)
        not_found = self.env["sale.order"].search(
            [("id", "in", orders.ids), ("oski_followup_pending", "=", False)])
        self.assertEqual(not_found, orders - running)
        self.assertEqual(self.env["sale.order"].search(
            [("id", "in", orders.ids), ("oski_followup_pending", "in", [False])]),
            orders - running)
        self.assertEqual(orders.filtered("oski_followup_pending"), running)
        view = self.env.ref("oski_sale_quotation_followup.view_sales_order_filter_oski_followup")
        self.assertIn("oski_followup_pending", view.arch_db)

    def test_cron_is_noupdate(self):
        data = self.env["ir.model.data"].search([
            ("module", "=", "oski_sale_quotation_followup"),
            ("name", "=", "ir_cron_oski_quotation_followup")])
        self.assertTrue(data.noupdate)
