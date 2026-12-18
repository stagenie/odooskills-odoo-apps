{
    "name": "Quotation Follow-up",
    "version": "19.0.1.0.0",
    "category": "Sales",
    "summary": "Automatic customer follow-up emails for quotations that stay unanswered.",
    "description": """
A quotation sent to a customer and left without an answer is the most common
leak in a sales funnel. This module sends the customer a short follow-up
email at the delays you choose (by default 3 and 7 days after the quotation
was sent) and stops by itself as soon as the quotation is confirmed,
cancelled, expired, answered by the customer, or flagged "No follow-up".

It writes to the customer. To remind the salesperson before the validity
date, use the separate quotation auto-expiry module: the two coexist.
""",
    "author": "OdooSkills",
    "website": "https://apps.odooskills.com",
    "support": "apps@odooskills.com",
    "license": "LGPL-3",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01_chatter.png",
        "static/description/screenshot_02_steps.png",
    ],
    "depends": ["sale_management"],
    "data": [
        "security/ir.model.access.csv",
        "security/ir_rules.xml",
        "data/mail_template.xml",
        "data/steps.xml",
        "data/ir_cron.xml",
        "views/oski_quotation_followup_step_views.xml",
        "views/sale_order_views.xml",
    ],
    "installable": True,
    "application": False,
}
