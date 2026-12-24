from odoo.exceptions import AccessError, UserError
from odoo.tests.common import TransactionCase


class TestExportLog(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Log = cls.env["oski.export.log"]
        cls.before = cls.Log.search([]).ids  # les lignes déjà dans la base ne comptent pas
        cls.partners = cls.env["res.partner"].create([
            {"name": "Export A", "ref": "EA"},
            {"name": "Export B", "ref": "EB"},
        ])
        cls.exporter = cls.env["res.users"].create({
            "name": "Exportateur", "login": "exportateur@example.com",
            "group_ids": [(6, 0, [
                cls.env.ref("base.group_user").id,
                cls.env.ref("base.group_allow_export").id,
            ])],
        })

    def _logs(self, model_name="res.partner"):
        return self.Log.search([("model_name", "=", model_name), ("id", "not in", self.before)])

    def test_export_leaves_a_trace(self):
        self.partners.with_user(self.exporter).export_data(["name", "ref"])
        log = self._logs()
        self.assertEqual(len(log), 1)
        self.assertEqual(log.user_id, self.exporter)
        self.assertEqual(log.record_count, 2, "Deux contacts exportés, deux lignes comptées.")
        self.assertEqual(log.field_count, 2)
        self.assertIn("ref", log.field_names)
        self.assertEqual(log.model_label, self.env["ir.model"]._get("res.partner").name)

    def test_each_export_is_a_separate_line(self):
        records = self.partners.with_user(self.exporter)
        records.export_data(["name"])
        records.export_data(["ref"])
        self.assertEqual(len(self._logs()), 2)

    def test_refused_export_logs_nothing(self):
        forbidden = self.env["res.users"].create({
            "name": "Sans droit", "login": "sansdroit@example.com",
            "group_ids": [(6, 0, [self.env.ref("base.group_user").id])],
        })
        with self.assertRaises(UserError):
            self.partners.with_user(forbidden).export_data(["name"])
        self.assertFalse(
            self._logs(),
            "Un export refusé n'a rien fait sortir : il ne doit rien inscrire.",
        )

    def test_empty_selection_is_counted_as_zero(self):
        self.env["res.partner"].with_user(self.exporter).export_data(["name"])
        log = self._logs()
        self.assertEqual(len(log), 1)
        self.assertEqual(log.record_count, 0)

    def test_the_journal_does_not_log_its_own_export(self):
        self.partners.with_user(self.exporter).export_data(["name"])
        self._logs().with_user(self.exporter).export_data(["model_name"])
        self.assertFalse(
            self._logs("oski.export.log"),
            "Exporter le journal ne doit pas produire de ligne de journal.",
        )

    def test_long_field_list_is_truncated(self):
        many = ["name"] * 900
        self.partners.with_user(self.exporter).export_data(many)
        log = self._logs()
        self.assertEqual(log.field_count, 900)
        self.assertLessEqual(len(log.field_names), 2000)

    def test_batched_export_is_a_single_line(self):
        """Odoo 20 découpe l'export en lots de ``IN_MAX`` enregistrements
        (``web/controllers/export.py``) : un seul geste, une seule ligne."""
        from odoo.tools import split_every
        from odoo.tools.constants import IN_MAX
        partners = self.env["res.partner"].create(
            [{"name": "Lot %d" % i} for i in range(IN_MAX + 5)]
        )
        Partner = self.env["res.partner"].with_user(self.exporter)
        for batch in split_every(IN_MAX, partners.ids, Partner.browse):
            batch.export_data(["name"])
        log = self._logs()
        self.assertEqual(len(log), 1, "Un export découpé en lots reste un seul export.")
        self.assertEqual(log.record_count, IN_MAX + 5)

    def test_each_user_reads_their_own_lines(self):
        """Chacun lit ses propres lignes, un administrateur les lit toutes."""
        users = self.exporter
        for login, group in (("autre@example.com", "base.group_user"), ("chef@example.com", "base.group_system")):
            users += self.env["res.users"].create({
                "name": login, "login": login,
                "group_ids": [(6, 0, [self.env.ref(group).id, self.env.ref("base.group_allow_export").id])],
            })
        exporter, other, admin = users
        self.partners.with_user(exporter).export_data(["name"])
        self.partners.with_user(other).export_data(["ref"])
        logs = self._logs()
        self.assertEqual(len(logs), 2)
        for user in (exporter, other):
            own = self.Log.with_user(user).search([("model_name", "=", "res.partner")])
            self.assertEqual(own.user_id, user)
            self.assertEqual(self.Log.with_user(user).search_count([("id", "in", logs.ids)]), 1)
            own.read(["field_names"])
            with self.assertRaises(AccessError):
                (logs - own).with_user(user).read(["field_names"])
        self.assertEqual(self.Log.with_user(admin).search([("id", "in", logs.ids)]), logs)
