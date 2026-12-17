# -*- coding: utf-8 -*-
from odoo import fields, models

ARABIC = "ar_001"


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    oski_amount_words_mode = fields.Selection(
        related="company_id.oski_amount_words_mode", readonly=False)

    def set_values(self):
        super().set_values()
        if self.company_id.oski_amount_words_mode == "document_ar":
            self._oski_install_arabic()

    def _oski_install_arabic(self):
        """Install Arabic with the standard wizard when it is not active, so
        the Arabic line (words and unit labels) can print."""
        Lang = self.env["res.lang"].sudo().with_context(active_test=False)
        arabic = Lang.search([("code", "=", ARABIC)], limit=1)
        if not arabic or arabic.active:
            return
        wizard = self.env["base.language.install"].sudo().create({
            "lang_ids": [fields.Command.set(arabic.ids)],
            "overwrite": False,
        })
        wizard.lang_install()
