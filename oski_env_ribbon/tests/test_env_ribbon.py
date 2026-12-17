import json

from odoo.tests import HttpCase, new_test_user, tagged

KEY = "oski_env_ribbon"


class RibbonCase:
    def _set(self, **values):
        params = self.env["ir.config_parameter"].sudo()
        for key, value in values.items():
            params.set_param(f"{KEY}.{key}", value)

    def _info(self, user):
        """Session info as the browser gets it: embedded in the /odoo page."""
        self.authenticate(user.login, user.login)
        html = self.url_open("/odoo").text
        marker = "odoo.__session_info__ = "
        self.assertIn(marker, html)
        info, _end = json.JSONDecoder().raw_decode(html[html.index(marker) + len(marker):])
        return info


@tagged("post_install", "-at_install")
class TestEnvRibbon(RibbonCase, HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["res.lang"]._activate_lang("en_US")
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
        cls.internal = new_test_user(cls.env, login="ribbon_internal", groups="base.group_user")
        cls.portal = new_test_user(cls.env, login="ribbon_portal", groups="base.group_portal")

    def test_session_info_has_ribbon(self):
        self._set(name="TEST", color="#ffffff", background="#112233")
        ribbon = self._info(self.internal)[KEY]
        self.assertEqual(ribbon["name"], "TEST")
        self.assertEqual(ribbon["background"], "#112233")

    def test_no_param_no_ribbon(self):
        self._set(name="", show_db="0")
        self.assertNotIn(KEY, self._info(self.internal))

    def test_portal_user_no_ribbon(self):
        self._set(name="TEST")
        self.assertNotIn(KEY, self._info(self.portal))

    def test_color_sanitized(self):
        self._set(name="X", color="red;} body{display:none", background="url(http://x)")
        ribbon = self._info(self.internal)[KEY]
        self.assertEqual(ribbon["color"], "#ffffff")
        self.assertEqual(ribbon["background"], "#c0392b")
        self._set(color="#FFF", background="Orange")
        ribbon = self._info(self.internal)[KEY]
        self.assertEqual(ribbon["color"], "#fff")
        self.assertEqual(ribbon["background"], "orange")
        self._set(color="#12345", background="expression(alert(1))")
        ribbon = self._info(self.internal)[KEY]
        self.assertEqual(ribbon["color"], "#ffffff")
        self.assertEqual(ribbon["background"], "#c0392b")

    def test_name_truncated(self):
        self._set(name="A" * 50)
        self.assertEqual(len(self._info(self.internal)[KEY]["name"]), 30)

    def test_show_db_alone(self):
        self._set(name="", show_db="1")
        ribbon = self._info(self.internal)[KEY]
        self.assertTrue(ribbon["show_db"])
        self.assertEqual(ribbon["name"], "")


@tagged("post_install", "-at_install")
class TestEnvRibbonTour(RibbonCase, HttpCase):
    def test_ribbon_tour_present(self):
        self._set(name="RECETTE")
        self.start_tour("/odoo", "oski_env_ribbon_tour", login="admin")

    def test_ribbon_tour_absent(self):
        self._set(name="", show_db="0")
        self.start_tour("/odoo", "oski_env_ribbon_absent_tour", login="admin")
