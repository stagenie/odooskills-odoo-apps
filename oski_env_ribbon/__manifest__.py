{
    "name": "Environment Ribbon",
    "version": "19.0.1.0.0",
    "category": "Technical",
    "summary": "Corner ribbon showing the environment (test, staging...) from system parameters.",
    "description": """
Shows a diagonal ribbon in the bottom-left corner of the backend, with a text and
colors taken from system parameters. An empty text with the database name off
means no ribbon at all, so a restored production database never shows one by
mistake.
""",
    "author": "OdooSkills",
    "website": "https://apps.odooskills.com",
    "support": "apps@odooskills.com",
    "license": "LGPL-3",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01_list.png",
        "static/description/screenshot_02_phone.png",
        "static/description/screenshot_03_parameters.png",
    ],
    "depends": ["web"],
    "data": ["data/ir_config_parameter.xml"],
    "assets": {
        "web.assets_backend": [
            "oski_env_ribbon/static/src/ribbon/*",
        ],
        "web.assets_tests": [
            "oski_env_ribbon/static/tests/tours/**/*",
        ],
    },
    "installable": True,
    "application": False,
}
