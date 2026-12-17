# -*- coding: utf-8 -*-
from freezegun import freeze_time

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged("post_install", "-at_install")
class TestTaskTimer(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["res.lang"]._activate_lang("en_US")
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US", tracking_disable=True))
        cls.company = cls.env.company
        cls.company.write({"oski_timer_step": "5", "oski_timer_max_hours": 12.0})
        cls.Timer = cls.env["oski.task.timer"]
        cls.Line = cls.env["account.analytic.line"]

        def user(login, groups, employee=True):
            usr = new_test_user(
                cls.env, login=login,
                groups="base.group_user,project.group_project_user," + groups,
                company_id=cls.company.id, company_ids=[Command.set(cls.company.ids)],
                lang="en_US")  # the activity note follows its owner's language
            if employee:
                cls.env["hr.employee"].create({
                    "name": login, "user_id": usr.id, "company_id": cls.company.id})
            return usr

        cls.user_a = user("ott_user_a", "hr_timesheet.group_hr_timesheet_user")
        cls.user_b = user("ott_user_b", "hr_timesheet.group_hr_timesheet_user")
        cls.manager = user("ott_manager", "hr_timesheet.group_hr_timesheet_approver")
        cls.user_noemp = user("ott_noemp", "hr_timesheet.group_hr_timesheet_user", employee=False)

        cls.project = cls.env["project.project"].create({
            "name": "OTT Project", "allow_timesheets": True,
            "privacy_visibility": "employees", "company_id": cls.company.id})
        cls.task_1 = cls.env["project.task"].create({"name": "OTT Task One", "project_id": cls.project.id})
        cls.task_2 = cls.env["project.task"].create({"name": "OTT Task Two", "project_id": cls.project.id})

    # helpers ------------------------------------------------------------
    def _open_timer(self, task, user):
        return self.Timer.sudo().search([
            ("task_id", "=", task.id), ("user_id", "=", user.id), ("state", "!=", "stopped")])

    def _task(self, task, user):
        self.env.invalidate_all()
        return task.with_user(user)

    def _stop_wizard(self, task, user):
        action = self._task(task, user).action_oski_timer_stop()
        self.assertEqual(action["res_model"], "oski.task.timer.stop")
        return self.env[action["res_model"]].with_user(user).with_context(
            **action.get("context", {})).create({})

    def _lines(self, task):
        return self.Line.sudo().search([("task_id", "=", task.id)])

    # tests --------------------------------------------------------------
    def test_start_pause_resume_stop(self):
        with freeze_time("2026-12-01 08:00:00"):
            self._task(self.task_1, self.user_a).action_oski_timer_start()
            self.assertEqual(self._task(self.task_1, self.user_a).oski_timer_state, "running")
        with freeze_time("2026-12-01 08:10:00"):
            self._task(self.task_1, self.user_a).action_oski_timer_pause()
            self.assertEqual(self._task(self.task_1, self.user_a).oski_timer_state, "paused")
        with freeze_time("2026-12-01 08:30:00"):
            # paused: the clock does not move
            self.assertEqual(self._task(self.task_1, self.user_a).oski_timer_elapsed, 600)
            self._task(self.task_1, self.user_a).action_oski_timer_resume()
            self.assertEqual(self._task(self.task_1, self.user_a).oski_timer_state, "running")
        with freeze_time("2026-12-01 08:45:00"):
            task = self._task(self.task_1, self.user_a)
            self.assertEqual(task.oski_timer_elapsed, 25 * 60)
            wizard = self._stop_wizard(self.task_1, self.user_a)
            self.assertAlmostEqual(wizard.oski_duration, 25 / 60, places=4)
            self.assertEqual(wizard.oski_description, "OTT Task One")
            wizard.action_confirm()
        timer = self.Timer.sudo().search([("task_id", "=", self.task_1.id), ("user_id", "=", self.user_a.id)])
        self.assertEqual(timer.state, "stopped")
        line = self._lines(self.task_1)
        self.assertEqual(len(line), 1)
        self.assertAlmostEqual(line.unit_amount, 25 / 60, places=4)
        self.assertEqual(line.user_id, self.user_a)
        self.assertEqual(line.employee_id.user_id, self.user_a)
        self.assertEqual(line.project_id, self.project)
        self.assertEqual(line.name, "OTT Task One")
        self.assertFalse(self._task(self.task_1, self.user_a).oski_timer_state)

    def test_rounding_step(self):
        self.assertAlmostEqual(self.company._oski_timer_round(7 * 60), 10 / 60, places=4)
        self.company.oski_timer_step = "1"
        self.assertAlmostEqual(self.company._oski_timer_round(7 * 60 + 30), 8 / 60, places=4)
        self.company.oski_timer_step = "15"
        self.assertAlmostEqual(self.company._oski_timer_round(7 * 60), 15 / 60, places=4)
        self.assertEqual(self.company._oski_timer_round(0), 0.0)
        self.company.oski_timer_step = "5"

        with freeze_time("2026-12-01 08:00:00"):
            self._task(self.task_1, self.user_a).action_oski_timer_start()
        with freeze_time("2026-12-01 08:07:00"):
            wizard = self._stop_wizard(self.task_1, self.user_a)
            self.assertAlmostEqual(wizard.oski_duration, 10 / 60, places=4)
            self.assertAlmostEqual(round(wizard.oski_duration, 4), 0.1667)
            wizard.action_confirm()
        self.assertAlmostEqual(self._lines(self.task_1).unit_amount, 10 / 60, places=4)

        # zero second: nothing to create
        with freeze_time("2026-12-01 09:00:00"):
            self._task(self.task_2, self.user_a).action_oski_timer_start()
            wizard = self._stop_wizard(self.task_2, self.user_a)
            self.assertEqual(wizard.oski_duration, 0.0)
            with self.assertRaisesRegex(UserError, "Nothing to record"):
                wizard.action_confirm()
        self.assertFalse(self._lines(self.task_2))
        # the timer can still be discarded without any line
        wizard.action_discard()
        self.assertFalse(self._open_timer(self.task_2, self.user_a))
        self.assertFalse(self._lines(self.task_2))

    def test_second_task_pauses_first(self):
        with freeze_time("2026-12-01 08:00:00"):
            self._task(self.task_1, self.user_a).action_oski_timer_start()
        with freeze_time("2026-12-01 08:20:00"):
            self._task(self.task_2, self.user_a).action_oski_timer_start()
            self.assertEqual(self._open_timer(self.task_1, self.user_a).state, "paused")
            self.assertEqual(self._open_timer(self.task_2, self.user_a).state, "running")
        with freeze_time("2026-12-01 08:50:00"):
            self.assertEqual(self._task(self.task_1, self.user_a).oski_timer_elapsed, 20 * 60)
            self.assertEqual(self._task(self.task_2, self.user_a).oski_timer_elapsed, 30 * 60)
            # back to the first task: the second one pauses in turn
            self._task(self.task_1, self.user_a).action_oski_timer_start()
            self.assertEqual(self._open_timer(self.task_1, self.user_a).state, "running")
            self.assertEqual(self._open_timer(self.task_2, self.user_a).state, "paused")
        self.assertEqual(self.Timer.sudo().search_count([
            ("user_id", "=", self.user_a.id), ("state", "=", "running")]), 1)

    def test_two_users_same_task(self):
        with freeze_time("2026-12-01 08:00:00"):
            self._task(self.task_1, self.user_a).action_oski_timer_start()
        with freeze_time("2026-12-01 08:15:00"):
            self._task(self.task_1, self.user_b).action_oski_timer_start()
            self.assertEqual(self._open_timer(self.task_1, self.user_a).state, "running")
        with freeze_time("2026-12-01 08:30:00"):
            self.assertEqual(self._task(self.task_1, self.user_a).oski_timer_elapsed, 30 * 60)
            self.assertEqual(self._task(self.task_1, self.user_b).oski_timer_elapsed, 15 * 60)
            self._stop_wizard(self.task_1, self.user_b).action_confirm()
            self.assertEqual(self._open_timer(self.task_1, self.user_a).state, "running")
            self.assertFalse(self._open_timer(self.task_1, self.user_b))
        line = self._lines(self.task_1)
        self.assertEqual(len(line), 1)
        self.assertEqual(line.user_id, self.user_b)
        self.assertAlmostEqual(line.unit_amount, 15 / 60, places=4)

    def test_auto_stop_after_max_hours(self):
        with freeze_time("2026-12-01 08:00:00"):
            self._task(self.task_1, self.user_a).action_oski_timer_start()
        with freeze_time("2026-12-02 13:00:00"):
            self._task(self.task_2, self.user_b).action_oski_timer_start()
        with freeze_time("2026-12-02 14:00:00"):
            timer_a = self._open_timer(self.task_1, self.user_a)
            timer_b = self._open_timer(self.task_2, self.user_b)
            self.Timer._oski_cron_auto_stop()
            self.env.invalidate_all()
            self.assertEqual(timer_a.state, "stopped")
            self.assertEqual(timer_b.state, "running", "1 h is under the 12 h limit")
        activity = self.task_1.sudo().activity_ids.filtered(lambda a: a.user_id == self.user_a)
        self.assertEqual(len(activity), 1)
        self.assertIn("30:00", activity.note)
        # the limit is said in whole hours, not as a clock duration ("12:00 hours")
        self.assertIn("after 12 hours", activity.note)
        self.assertNotIn("12:00", activity.note)
        self.assertFalse(self._lines(self.task_1), "auto-stop must never create a timesheet line")
        # a second cron run does not duplicate the activity
        with freeze_time("2026-12-02 15:00:00"):
            self.Timer._oski_cron_auto_stop()
        self.assertEqual(len(self.task_1.sudo().activity_ids.filtered(lambda a: a.user_id == self.user_a)), 1)

    def test_user_without_employee(self):
        with self.assertRaisesRegex(UserError, "employee"):
            self._task(self.task_1, self.user_noemp).action_oski_timer_start()
        self.assertFalse(self._open_timer(self.task_1, self.user_noemp))

    def test_cannot_stop_other_user_timer(self):
        with freeze_time("2026-12-01 08:00:00"):
            self._task(self.task_1, self.user_a).action_oski_timer_start()
        timer_a = self._open_timer(self.task_1, self.user_a)
        with freeze_time("2026-12-01 08:30:00"):
            with self.assertRaises(AccessError):
                timer_a.with_user(self.user_b).action_pause()
            with self.assertRaises(AccessError):
                timer_a.with_user(self.user_b).action_stop()
            with self.assertRaises(AccessError):
                timer_a.with_user(self.user_b).write({"state": "stopped"})
            with self.assertRaises(AccessError):
                self.env["oski.task.timer.stop"].with_user(self.user_b).create(
                    {"oski_timer_id": timer_a.id}).action_confirm()
            # a manager reads every timer, but cannot stop someone else's
            self.env.invalidate_all()
            self.assertEqual(timer_a.with_user(self.manager).state, "running")
            with self.assertRaises(AccessError):
                timer_a.with_user(self.manager).action_pause()
            # nobody can take over a timer
            with self.assertRaises(AccessError):
                timer_a.with_user(self.user_a).write({"user_id": self.user_b.id})
            # a user cannot open a timer in someone else's name
            with self.assertRaises(AccessError):
                self.Timer.with_user(self.user_b).create(
                    {"task_id": self.task_2.id, "user_id": self.user_a.id})
            # the task buttons only act on the caller's own timer
            with self.assertRaises(UserError):
                self._task(self.task_1, self.user_b).action_oski_timer_pause()
        self.assertEqual(self._open_timer(self.task_1, self.user_a).state, "running")
        self.assertFalse(self._lines(self.task_1))

    # fix round 1 ----------------------------------------------------------
    def test_owner_cannot_write_or_create_timer(self):
        with freeze_time("2026-12-01 08:00:00"):
            self._task(self.task_1, self.user_a).action_oski_timer_start()
        timer = self._open_timer(self.task_1, self.user_a).with_user(self.user_a)
        for vals in ({"state": "stopped"}, {"state": "paused"},
                     {"start": "2026-11-01 08:00:00"}, {"auto_stopped": True},
                     {"paused_seconds": 0.0}, {"stop_date": "2026-12-01 09:00:00"}):
            with self.assertRaises(AccessError, msg=str(vals)):
                timer.write(vals)
        with self.assertRaises(AccessError):
            self.Timer.with_user(self.user_a).create({"task_id": self.task_2.id})
        # the normal flow still works for the owner
        with freeze_time("2026-12-01 08:10:00"):
            self._task(self.task_1, self.user_a).action_oski_timer_pause()
        with freeze_time("2026-12-01 08:20:00"):
            self._task(self.task_1, self.user_a).action_oski_timer_resume()
        with freeze_time("2026-12-01 08:30:00"):
            self._stop_wizard(self.task_1, self.user_a).action_confirm()
        self.assertAlmostEqual(self._lines(self.task_1).unit_amount, 20 / 60, places=4)

    def test_start_twice_is_idempotent(self):
        with freeze_time("2026-12-01 08:00:00"):
            action = self._task(self.task_1, self.user_a).action_oski_timer_start()
            self.assertEqual(action, {"type": "ir.actions.client", "tag": "soft_reload"})
        with freeze_time("2026-12-01 08:05:00"):
            self._task(self.task_1, self.user_a).action_oski_timer_start()
            timer = self._open_timer(self.task_1, self.user_a)
            self.assertEqual(len(timer), 1)
            self.assertEqual(timer.state, "running")
            self.assertEqual(self._task(self.task_1, self.user_a).oski_timer_elapsed, 300)

    def test_archived_task(self):
        archived = self.env["project.task"].create({
            "name": "OTT Archived", "project_id": self.project.id, "active": False})
        with self.assertRaisesRegex(UserError, "archived"):
            self._task(archived, self.user_a).action_oski_timer_start()
        # a paused timer left on a task archived later is stopped by the cron
        with freeze_time("2026-12-01 08:00:00"):
            self._task(self.task_2, self.user_a).action_oski_timer_start()
        with freeze_time("2026-12-01 08:10:00"):
            self._task(self.task_2, self.user_a).action_oski_timer_pause()
        timer = self._open_timer(self.task_2, self.user_a)
        self.task_2.active = False
        with freeze_time("2026-12-01 09:00:00"):
            self.Timer._oski_cron_auto_stop()
        self.assertEqual(timer.state, "stopped")
        activity = self.task_2.with_context(active_test=False).sudo().activity_ids.filtered(
            lambda a: a.user_id == self.user_a)
        self.assertEqual(len(activity), 1)
        self.assertIn("00:10", activity.note)
        self.assertFalse(self._lines(self.task_2))

    def test_auto_stop_activity_in_owner_language(self):
        """The cron runs as superuser in English: the activity follows its owner's language."""
        self.env["res.lang"]._activate_lang("fr_FR")
        self.user_a.sudo().lang = "fr_FR"
        with freeze_time("2026-12-01 08:00:00"):
            self._task(self.task_1, self.user_a).action_oski_timer_start()
        with freeze_time("2026-12-02 14:00:00"):
            self.Timer.with_context(lang="en_US")._oski_cron_auto_stop()
        activity = self.task_1.sudo().activity_ids.filtered(lambda a: a.user_id == self.user_a)
        self.assertEqual(len(activity), 1)
        self.assertEqual(activity.summary, "Minuteur oublié arrêté")
        self.assertIn("a été arrêté automatiquement", activity.note)
        self.assertRegex(str(activity.note), r"au bout de 12(\xa0|&nbsp;)heures")
        self.assertIn("Aucune ligne de feuille de temps", activity.note)
        self.assertNotIn("Forgotten", activity.summary)

    def test_elapsed_hours_for_the_list(self):
        """The timers list shows hours:minutes (float_time), not raw seconds."""
        from odoo.tools.misc import format_duration
        with freeze_time("2026-12-01 08:00:00"):
            self._task(self.task_1, self.user_a).action_oski_timer_start()
        with freeze_time("2026-12-01 09:02:05"):  # 3725 s
            timer = self._open_timer(self.task_1, self.user_a)
            self.env.invalidate_all()
            self.assertEqual(timer.elapsed_seconds, 3725)
            self.assertAlmostEqual(timer.elapsed_hours, 1.0347, places=4)
            self.assertEqual(format_duration(timer.elapsed_hours), "01:02")
        arch = self.env.ref("oski_project_task_timer.oski_task_timer_view_list").arch
        self.assertIn('name="elapsed_hours" widget="float_time"', arch)
        self.assertNotIn('name="elapsed_seconds"', arch)

    def test_auto_stop_note_one_hour_limit(self):
        """A 1 h limit reads "after 1 hour" (not "1 hours"), in English and in French."""
        self.company.oski_timer_max_hours = 1.0
        self.env["res.lang"]._activate_lang("fr_FR")
        self.user_b.sudo().lang = "fr_FR"
        with freeze_time("2026-12-01 08:00:00"):
            self._task(self.task_1, self.user_a).action_oski_timer_start()
            self._task(self.task_2, self.user_b).action_oski_timer_start()
        with freeze_time("2026-12-01 09:20:00"):
            self.Timer.with_context(lang="en_US")._oski_cron_auto_stop()
        note_en = self.task_1.sudo().activity_ids.filtered(lambda a: a.user_id == self.user_a).note
        note_fr = self.task_2.sudo().activity_ids.filtered(lambda a: a.user_id == self.user_b).note
        self.assertIn("stopped automatically after 1 hour.", note_en)
        self.assertNotIn("hours", note_en)
        self.assertIn("arrêté automatiquement au bout d'une heure.", str(note_fr).replace("&#39;", "'"))

    # final review ---------------------------------------------------------
    def _company_b(self):
        company_b = self.env["res.company"].create({"name": "OTT Company B"})
        user = new_test_user(
            self.env, login="ott_user_mc",
            groups="base.group_user,project.group_project_user,hr_timesheet.group_hr_timesheet_user",
            company_id=self.company.id, company_ids=[Command.set((self.company | company_b).ids)],
            lang="en_US")
        project_b = self.env["project.project"].create({
            "name": "OTT Project B", "allow_timesheets": True,
            "privacy_visibility": "employees", "company_id": company_b.id})
        task_b = self.env["project.task"].create({"name": "OTT Task B", "project_id": project_b.id})
        return company_b, user, task_b

    def test_running_timer_in_inactive_company_is_paused(self):
        """A timer running in a company that is not active in the switcher is
        still paused when the user starts another one."""
        company_b, user, task_b = self._company_b()
        for company in (self.company, company_b):
            self.env["hr.employee"].create({
                "name": "OTT MC %s" % company.name, "user_id": user.id, "company_id": company.id})
        both = (self.company | company_b).ids
        with freeze_time("2026-12-01 08:00:00"):
            self._task(task_b, user).with_context(allowed_company_ids=both).action_oski_timer_start()
        with freeze_time("2026-12-01 08:20:00"):
            # only company A active
            self._task(self.task_1, user).with_context(
                allowed_company_ids=self.company.ids).action_oski_timer_start()
        self.assertEqual(self._open_timer(task_b, user).state, "paused")
        self.assertEqual(self._open_timer(self.task_1, user).state, "running")
        # resume the A timer after starting B again: the B timer pauses too
        with freeze_time("2026-12-01 08:30:00"):
            self._task(task_b, user).with_context(allowed_company_ids=both).action_oski_timer_start()
            self.assertEqual(self._open_timer(self.task_1, user).state, "paused")
            self._task(self.task_1, user).with_context(
                allowed_company_ids=self.company.ids).action_oski_timer_resume()
        self.assertEqual(self._open_timer(task_b, user).state, "paused")
        self.assertEqual(self._open_timer(self.task_1, user).state, "running")

    def test_employee_check_follows_timesheet_rule(self):
        """Same rule as hr_timesheet: a single employee among the active
        companies is enough, even on a project without company."""
        company_b, user, task_b = self._company_b()
        self.env["hr.employee"].create({
            "name": "OTT MC B", "user_id": user.id, "company_id": company_b.id})
        project_nc = self.env["project.project"].create({
            "name": "OTT No Company", "allow_timesheets": True,
            "privacy_visibility": "employees", "company_id": False})
        task_nc = self.env["project.task"].create({"name": "OTT Task NC", "project_id": project_nc.id})
        both = (self.company | company_b).ids
        with freeze_time("2026-12-01 08:00:00"):
            self._task(task_nc, user).with_context(allowed_company_ids=both).action_oski_timer_start()
        with freeze_time("2026-12-01 08:30:00"):
            action = self._task(task_nc, user).with_context(
                allowed_company_ids=both).action_oski_timer_stop()
            self.env[action["res_model"]].with_user(user).with_context(
                allowed_company_ids=both, **action.get("context", {})).create({}).action_confirm()
        line = self._lines(task_nc)
        self.assertEqual(len(line), 1)
        self.assertEqual(line.employee_id.company_id, company_b)
        # no employee among the active companies: refused, like hr_timesheet
        with self.assertRaisesRegex(UserError, "employee"):
            self._task(task_nc, user).with_context(
                allowed_company_ids=self.company.ids).action_oski_timer_start()

    def test_other_user_cannot_read_timer(self):
        with freeze_time("2026-12-01 08:00:00"):
            self._task(self.task_1, self.user_a).action_oski_timer_start()
        timer_a = self._open_timer(self.task_1, self.user_a)
        self.env.invalidate_all()
        with self.assertRaises(AccessError):
            timer_a.with_user(self.user_b).read(["state"])
        self.assertFalse(self.Timer.with_user(self.user_b).search([("id", "=", timer_a.id)]))
