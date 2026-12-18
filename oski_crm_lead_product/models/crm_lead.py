from odoo import api, fields, models


class CrmLead(models.Model):
    _inherit = "crm.lead"

    oski_line_ids = fields.One2many(
        "oski.crm.lead.line", "lead_id", string="Products", copy=True)
    oski_line_count = fields.Integer(
        string="Product lines", compute="_compute_oski_line_count")
    expected_revenue = fields.Monetary(
        compute="_compute_expected_revenue_from_lines", store=True, readonly=False)

    @api.depends("oski_line_ids")
    def _compute_oski_line_count(self):
        for lead in self:
            lead.oski_line_count = len(lead.oski_line_ids)

    @api.depends("oski_line_ids.price_subtotal")
    def _compute_expected_revenue_from_lines(self):
        for lead in self:
            if lead.oski_line_ids:
                lead.expected_revenue = sum(lead.oski_line_ids.mapped("price_subtotal"))
            else:
                # no line: the amount stays whatever it was (manual entry)
                lead.expected_revenue = lead.expected_revenue

    @api.model_create_multi
    def create(self, vals_list):
        leads = super().create(vals_list)
        # lines given at creation win over the amount typed in the same request
        leads.filtered("oski_line_ids")._compute_expected_revenue_from_lines()
        return leads

    def _merge_data(self, fnames=None):
        data = super()._merge_data(fnames)
        # with product lines the merged amount is their total, not the first lead's amount
        if self.oski_line_ids:
            data.pop("expected_revenue", None)
        return data

    def _merge_dependences(self, opportunities):
        # the merged leads are deleted afterwards: their product lines move to the kept lead
        opportunities.oski_line_ids.write({"lead_id": self.id})
        return super()._merge_dependences(opportunities)
