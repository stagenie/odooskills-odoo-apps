import base64

from lxml import html

from odoo.tools.binary import BinaryBytes

from odoo.tests.common import HttpCase, TransactionCase, tagged

# PNG 1 x 1 complet (un en-tête seul n'est pas une image).
PNG_1PX = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


class TestLoginBranding(TransactionCase):

    def test_config_params_roundtrip(self):
        settings = self.env["res.config.settings"].create({
            "oski_login_bg_color": "#112233",
            "oski_login_accent_color": "#445566",
        })
        settings.execute()
        icp = self.env["ir.config_parameter"].sudo()
        self.assertEqual(icp.get_str("oski_login.bg_color"), "#112233")
        self.assertEqual(icp.get_str("oski_login.accent_color"), "#445566")

    def test_template_inherits_login_layout(self):
        view = self.env.ref("oski_login_branding.oski_login_branding")
        self.assertEqual(view.inherit_id.key, "web.login_layout")

    def test_company_login_logo_field(self):
        company = self.env.company
        company.oski_login_logo = BinaryBytes(PNG_1PX)
        self.assertEqual(company.oski_login_logo.content, PNG_1PX)


@tagged("post_install", "-at_install")
class TestLoginPageRendering(HttpCase):
    """La page /web/login doit réellement porter les couleurs et le logo, avec ou sans site web."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Avec un site web, la page de connexion est une page du site : le logo est celui de sa société.
        cls.with_website = "website.visitor" in cls.env  # in Odoo 20, base has a "website" model
        if cls.with_website:
            cls.company = cls.env["website"].search([], limit=1).company_id
        else:
            cls.company = cls.env["res.company"].search([], limit=1)
        # Les tests partent d'une page sans réglage, quel que soit le contenu de la base.
        cls.env["ir.config_parameter"].sudo().set_str("oski_login.bg_color", "")
        cls.env["ir.config_parameter"].sudo().set_str("oski_login.accent_color", "")
        cls.env["res.company"].with_context(active_test=False).search([]).oski_login_logo = False

    def test_login_page_shows_branding(self):
        icp = self.env["ir.config_parameter"].sudo()
        icp.set_str("oski_login.bg_color", "#112233")
        icp.set_str("oski_login.accent_color", "#445566")
        self.company.oski_login_logo = BinaryBytes(PNG_1PX)
        response = self.url_open("/web/login")
        self.assertEqual(response.status_code, 200)
        page = response.text
        self.assertIn("background-color: #112233", page)
        self.assertIn("background-color: #445566", page)
        # Le logo lui-même, pas seulement le préfixe : prouve le rendu du bloc,
        # que 20.0 masque quand la société garde le logo par défaut.
        self.assertIn("data:image;base64,%s" % base64.b64encode(PNG_1PX).decode(), page)

    def test_login_page_untouched_without_settings(self):
        response = self.url_open("/web/login")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("data:image;base64,", response.text)
        self.assertNotIn("!important; }", response.text)
        # Sans logo de connexion, le module laisse le comportement du cœur 20.0 :
        # bloc du logo société masqué tant que la société garde le logo par défaut,
        # et absent d'une page du site, qui a son propre en-tête.
        self.assertEqual(
            "/web/binary/company_logo" in response.text,
            not self.with_website and not self.company.uses_default_logo,
        )

    def test_website_login_page(self):
        """Avec un site web : l'en-tête du site reste, couleurs et logo entourent le formulaire."""
        if not self.with_website:
            self.skipTest("website is not installed")
        self.env["ir.config_parameter"].sudo().set_str("oski_login.accent_color", "#445566")
        other = self.env["res.company"].create({"name": "Other company", "sequence": -1})
        other.oski_login_logo = BinaryBytes(PNG_1PX)
        for path in ("/web/login", "/web/reset_password"):
            page = html.fromstring(self.url_open(path).content)
            self.assertTrue(page.xpath("//header[@id='top']"), path)
            self.assertFalse(page.xpath("//img[starts-with(@src, 'data:image')]"), "logo of another company")
            style = "".join(page.xpath("//main//style/text()"))
            self.assertIn("#445566", style)
        self.company.oski_login_logo = BinaryBytes(PNG_1PX)
        page = html.fromstring(self.url_open("/web/login").content)
        logo = page.xpath("//img[starts-with(@src, 'data:image')]")
        self.assertEqual(len(logo), 1)
        self.assertTrue(logo[0].xpath("following::div[contains(@class, 'oe_website_login_container')]//form"))

    def test_customised_website_layout(self):
        """Une mise en page de connexion changée sur le site : la page s'affiche toujours, sans erreur."""
        if not self.with_website:
            self.skipTest("website is not installed")
        self.env["ir.config_parameter"].sudo().set_str("oski_login.accent_color", "#445566")
        website = self.env["website"].search([], limit=1)
        layout = self.env.ref("website.login_layout").with_context(website_id=website.id)
        original = layout.arch_db
        # la dernière n'affiche pas le formulaire, avec ou sans le module ; elle ne doit pas donner d'erreur
        for content, shown in (("t-out=\"0 or None\"", False),):
            with self.subTest(content=content):
                arch = original.replace('t-out="0"', content)
                self.assertNotEqual(arch, original)
                layout.write({"arch": arch})
                response = self.url_open("/web/login")
                self.assertEqual(response.status_code, 200)
                self.assertTrue(html.fromstring(response.content).xpath("//header[@id='top']"))
                self.assertEqual("#445566" in response.text, shown)
                self.assertEqual("oe_login_form" in response.text, shown)
