from odoo.tests import HttpCase, tagged

from .common_i18n import activate_french


@tagged("post_install", "-at_install")
class TestModuleLink(HttpCase):
    """`/apps/m/<technical_name>` : lien stable écrit dans les fiches (suites)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.registry.clear_cache("routing")
        cls.addClassCleanup(cls.env.registry.clear_cache, "routing")

    def _module(self, technical_name, published=True, description=False):
        return self.env["oski.module"].create({
            "name": "Link Test %s" % technical_name,
            "technical_name": technical_name,
            "summary": "Résumé",
            "is_published": published,
            "description_html": description,
        })

    def test_redirects_to_canonical_page(self):
        module = self._module("oski_link_test_ok")
        self.authenticate(None, None)
        resp = self.url_open("/apps/m/oski_link_test_ok", allow_redirects=False)
        self.assertEqual(resp.status_code, 301)
        self.assertTrue(resp.headers["Location"].endswith(module.website_url))
        page = self.url_open("/apps/m/oski_link_test_ok")
        self.assertEqual(page.status_code, 200)
        self.assertIn("Link Test oski_link_test_ok", page.text)

    def test_french_link_stays_french(self):
        activate_french(self.env)
        module = self._module("oski_link_test_fr")
        self.authenticate(None, None)
        resp = self.url_open("/fr/apps/m/oski_link_test_fr", allow_redirects=False)
        self.assertEqual(resp.status_code, 301)
        self.assertIn("/fr" + module.website_url, resp.headers["Location"])

    def test_unknown_or_unpublished_is_404(self):
        self._module("oski_link_test_hidden", published=False)
        self.authenticate(None, None)
        self.assertEqual(self.url_open("/apps/m/oski_link_test_hidden").status_code, 404)
        self.assertEqual(self.url_open("/apps/m/oski_does_not_exist").status_code, 404)

    def test_lightbox_rendered_without_screenshots(self):
        """La description peut contenir des images même sans galerie : le
        modal d'agrandissement doit être là pour elles."""
        module = self._module(
            "oski_link_test_zoom",
            description='<p><img src="/web/image/1" alt="x"/></p>',
        )
        self.assertFalse(module.screenshot_ids)
        self.authenticate(None, None)
        html = self.url_open(module.website_url).text
        self.assertIn('id="oskiLightbox"', html)
        self.assertIn("oski-desc", html)


@tagged("post_install", "-at_install")
class TestScreenshotsByLang(HttpCase):
    """Galerie EN sur la page anglaise, galerie FR sur la page française."""

    def _shot(self, name):
        return self.env["ir.attachment"].create({
            "name": name, "raw": b"png", "public": True, "mimetype": "image/png",
        })

    def test_gallery_follows_language(self):
        en1 = self._shot("oski_lang_shot/screenshot_01_list.png")
        fr1 = self._shot("oski_lang_shot/screenshot_01_list_fr.png")
        module = self.env["oski.module"].create({
            "name": "Lang Shot", "technical_name": "oski_lang_shot",
            "is_published": True, "screenshot_ids": [(6, 0, [en1.id, fr1.id])],
        })
        self.assertEqual(module._screenshots_for_lang("en_US"), en1)
        self.assertEqual(module._screenshots_for_lang("fr_FR"), fr1)

    def test_french_page_falls_back_to_english_series(self):
        en1 = self._shot("oski_lang_only_en/screenshot_01_list.png")
        module = self.env["oski.module"].create({
            "name": "Lang Only EN", "technical_name": "oski_lang_only_en",
            "is_published": True, "screenshot_ids": [(6, 0, [en1.id])],
        })
        self.assertEqual(module._screenshots_for_lang("fr_FR"), en1)

    def test_arabic_gallery_shot_by_shot(self):
        """Page arabe : la capture _ar si elle existe, sinon l'anglaise ; EN et FR ignorent les _ar."""
        en1 = self._shot("oski_lang_ar/screenshot_01_list.png")
        en2 = self._shot("oski_lang_ar/screenshot_02_form.png")
        fr1 = self._shot("oski_lang_ar/screenshot_01_list_fr.png")
        fr2 = self._shot("oski_lang_ar/screenshot_02_form_fr.png")
        ar1 = self._shot("oski_lang_ar/screenshot_01_list_ar.png")
        module = self.env["oski.module"].create({
            "name": "Lang AR", "technical_name": "oski_lang_ar", "is_published": True,
            "screenshot_ids": [(6, 0, [en1.id, en2.id, fr1.id, fr2.id, ar1.id])],
        })
        self.assertEqual(module._screenshots_for_lang("ar_001").ids, [ar1.id, en2.id])
        self.assertEqual(module._screenshots_for_lang("en_US").ids, [en1.id, en2.id])
        self.assertEqual(module._screenshots_for_lang("fr_FR").ids, [fr1.id, fr2.id])

    def test_arabic_page_without_arabic_series(self):
        en1 = self._shot("oski_lang_ar_none/screenshot_01_list.png")
        fr1 = self._shot("oski_lang_ar_none/screenshot_01_list_fr.png")
        module = self.env["oski.module"].create({
            "name": "Lang AR none", "technical_name": "oski_lang_ar_none", "is_published": True,
            "screenshot_ids": [(6, 0, [en1.id, fr1.id])],
        })
        self.assertEqual(module._screenshots_for_lang("ar_001"), en1)

    def test_french_page_ignores_arabic_series(self):
        en1 = self._shot("oski_lang_ar_fr/screenshot_01_list.png")
        ar1 = self._shot("oski_lang_ar_fr/screenshot_01_list_ar.png")
        module = self.env["oski.module"].create({
            "name": "Lang AR FR", "technical_name": "oski_lang_ar_fr", "is_published": True,
            "screenshot_ids": [(6, 0, [en1.id, ar1.id])],
        })
        self.assertEqual(module._screenshots_for_lang("fr_FR"), en1)
        self.assertEqual(module._screenshots_for_lang("en_US"), en1)
