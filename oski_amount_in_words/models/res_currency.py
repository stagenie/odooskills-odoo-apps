# -*- coding: utf-8 -*-
import logging

from odoo import models

_logger = logging.getLogger(__name__)


class ResCurrency(models.Model):
    _inherit = "res.currency"

    def _oski_amount_words(self, amount, lang):
        """Amount in words in ``lang`` (wraps the core ``amount_to_text``).

        Returns "" when the language is not an installed one, when the
        currency has no unit label, or on any failure: a document must
        never crash because of this line.
        """
        self.ensure_one()
        try:
            if not lang or not self.env["res.lang"].search_count([("code", "=", lang)]):
                return ""
            localized = self.with_context(lang=lang)
            if not (localized.currency_unit_label or "").strip():
                return ""
            has_fraction = not self.is_zero(amount - int(amount))
            if has_fraction and not (localized.currency_subunit_label or "").strip():
                return ""
            return (self.with_context(lang=lang).amount_to_text(amount) or "").strip()
        except Exception:  # noqa: BLE001 - defensive on purpose
            _logger.info("oski_amount_in_words: no words for %s %s (%s)",
                         amount, self.name, lang, exc_info=True)
            return ""

    def _oski_document_words_parts(self, amount, partner, company):
        """(document words, Arabic words or "") - Arabic only in document_ar mode."""
        self.ensure_one()
        lang = (partner.lang or self.env.lang or "en_US")
        words = self._oski_amount_words(amount, lang)
        arabic = ""
        if (words and company.oski_amount_words_mode == "document_ar"
                and not lang.startswith("ar")):
            arabic = self._oski_amount_words(amount, "ar_001")
        return words, arabic

    def _oski_document_words(self, amount, partner, company):
        """Single string "words / arabic" (search, export; not for the PDF)."""
        words, arabic = self._oski_document_words_parts(amount, partner, company)
        return "%s / %s" % (words, arabic) if arabic else words
