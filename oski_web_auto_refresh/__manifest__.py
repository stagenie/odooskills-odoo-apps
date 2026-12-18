{
    "name": "Auto Refresh Views",
    "version": "18.0.1.0.0",
    "category": "Productivity",
    "summary": "Reload list and kanban views by themselves at an interval set per window action.",
    "description": """
Auto refresh of list and kanban views
=====================================

Set a number of seconds (at least 10) on a window action and its list and
kanban views reload by themselves at that interval, keeping the filters, the
grouping and the page.

- The reload is skipped while the browser tab is hidden, while a record is being edited and while records are selected, so nothing typed or selected is ever lost.
- The timer stops when you leave the view.
- 0 means no refresh, which is the default for every action.
- Administrators manage the refreshed views in Settings > Auto-refreshed views.
""",
    "author": "OdooSkills",
    "website": "https://apps.odooskills.com",
    "support": "apps@odooskills.com",
    "license": "LGPL-3",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01_views.png",
        "static/description/screenshot_02_action.png",
    ],
    "depends": ["web"],
    "data": [
        "views/ir_actions_act_window_views.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "oski_web_auto_refresh/static/src/views/*.js",
        ],
        "web.assets_unit_tests": [
            "oski_web_auto_refresh/static/tests/**/*",
        ],
    },
    "installable": True,
    "application": False,
}
