{
    'name': 'Work Order Tablet',
    'version': '19.0.1.0.5',
    'category': 'Manufacturing',
    'summary': "Touch-friendly, responsive shop floor execution for work orders — built to be used at the work center.",
    'description': """
Responsive shop floor execution interface (PC, tablet, phone) to run
Odoo Community work orders by touch and by scan: work center selection,
start/pause/finish of an order, timer, produced quantity and component
consumption. Requires only the standard Manufacturing app.
""",
    'author': 'OdooSkills',
    'website': 'https://apps.odooskills.com',
    'support': 'apps@odooskills.com',
    'license': 'LGPL-3',
    'depends': ['mrp', 'barcodes', 'web'],
    'data': [
        'views/shop_floor_action.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'oski_shop_floor/static/src/scss/shop_floor.scss',
            'oski_shop_floor/static/src/xml/shop_floor_templates.xml',
            'oski_shop_floor/static/src/js/scan_feedback.js',
            'oski_shop_floor/static/src/js/qty_format.js',
            'oski_shop_floor/static/src/js/use_shop_floor_scan.js',
            'oski_shop_floor/static/src/js/screen_workcenter.js',
            'oski_shop_floor/static/src/js/screen_orders.js',
            'oski_shop_floor/static/src/js/screen_detail.js',
            'oski_shop_floor/static/src/js/shop_floor_app.js',
        ],
        'web.assets_tests': [
            'oski_shop_floor/static/tests/tours/shop_floor_tour.js',
        ],
    },
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01_workcenters.png",
        "static/description/screenshot_02_orders.png",
        "static/description/screenshot_03_order_running.png",
        "static/description/screenshot_04_scan_component.png",
    ],
    'installable': True,
    'application': True,
}
