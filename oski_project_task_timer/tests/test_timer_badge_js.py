# -*- coding: utf-8 -*-
from odoo.addons.web.tests.test_js import unit_test_error_checker
from odoo.tests import HttpCase, tagged


def _hoot_hash(text):
    """Same hash as odoo/addons/web/tests/test_js.py HOOTCommon._generate_hash."""
    value = 0
    for char in text:
        value = (value << 5) - value + ord(char)
        value = value & 0xFFFFFFFF
    return f"{value:08x}"


@tagged("post_install", "-at_install")
class TestTimerBadgeJs(HttpCase):

    def test_timer_badge_hoot(self):
        """Runs only the Hoot tests of this module (static/tests/*.test.js)."""
        job = _hoot_hash("@oski_project_task_timer")
        self.browser_js(
            f"/web/tests?headless&loglevel=2&preset=desktop&timeout=15000&id={job}",
            "", "", login="admin", timeout=600,
            success_signal="[HOOT] Test suite succeeded",
            error_checker=unit_test_error_checker,
        )
