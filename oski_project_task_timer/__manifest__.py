# -*- coding: utf-8 -*-
{
    "name": "Task Timer",
    "version": "18.0.1.0.0",
    "category": "Services/Timesheets",
    "summary": "Start, pause and stop a timer on a task; stopping it fills your timesheet.",
    "description": """
Start, pause and stop a timer on a project task, from the task form or the
kanban card. One timer per user and per task; starting a timer on another
task pauses the running one. Stopping proposes a timesheet line rounded up to
the step set in the Timesheets settings (1, 5 or 15 minutes), with a
description you can correct. A forgotten timer is stopped automatically after
the maximum number of hours you set: no timesheet line is created, its owner
receives an activity instead.
""",
    "author": "OdooSkills",
    "website": "https://apps.odooskills.com",
    "support": "apps@odooskills.com",
    "license": "LGPL-3",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01_kanban.png",
        "static/description/screenshot_02_running.png",
        "static/description/screenshot_03_stop.png",
        "static/description/screenshot_04_timesheet.png",
        "static/description/screenshot_05_timers.png",
    ],
    "depends": ["hr_timesheet"],
    "data": [
        "security/ir.model.access.csv",
        "security/oski_task_timer_security.xml",
        "data/ir_cron.xml",
        "views/oski_task_timer_views.xml",
        "views/project_task_views.xml",
        "views/res_config_settings_views.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "oski_project_task_timer/static/src/**/*",
        ],
        "web.assets_unit_tests": [
            "oski_project_task_timer/static/tests/**/*",
        ],
    },
    "installable": True,
    "application": False,
}
