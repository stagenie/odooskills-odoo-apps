# -*- coding: utf-8 -*-
from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import float_compare, float_is_zero

APPROVER_GROUP = "oski_purchase_request.group_request_approver"
SEQUENCE_CODE = "oski.purchase.request"


class OskiPurchaseRequest(models.Model):
    _name = "oski.purchase.request"
    _description = "Purchase Request"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "id desc"
    # the requester keeps the chatter after submitting (no write access then)
    _mail_post_access = "read"

    name = fields.Char(
        string="Reference", required=True, readonly=True, copy=False, default="New", index="trigram")
    requested_by_id = fields.Many2one(
        "res.users", string="Requested by", required=True, index=True, tracking=True,
        default=lambda self: self.env.user)
    company_id = fields.Many2one(
        "res.company", string="Company", required=True, index=True,
        default=lambda self: self.env.company)
    date_wanted = fields.Date(string="Wanted Date", tracking=True)
    reason = fields.Text(string="Reason")
    line_ids = fields.One2many(
        "oski.purchase.request.line", "request_id", string="Requested Items", copy=True)
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("submitted", "Submitted"),
            ("approved", "Approved"),
            ("refused", "Refused"),
            ("ordered", "Ordered"),
            ("cancelled", "Cancelled"),
        ],
        string="Status", default="draft", required=True, copy=False, index=True, tracking=True,
        compute="_compute_state", store=True, readonly=False, group_expand=True)
    approver_id = fields.Many2one("res.users", string="Approver", copy=False, tracking=True)
    approval_date = fields.Datetime(string="Approval Date", copy=False)
    refuse_reason = fields.Text(string="Refusal Reason", copy=False, tracking=True)
    is_approver = fields.Boolean(string="Current User Approves", compute="_compute_is_approver")
    purchase_order_ids = fields.Many2many(
        "purchase.order", string="Requests for Quotation", compute="_compute_purchase_orders",
        groups="purchase.group_purchase_user")
    purchase_order_count = fields.Integer(
        string="RFQ Count", compute="_compute_purchase_orders", groups="purchase.group_purchase_user")

    # ------------------------------------------------------------------
    # computes
    # ------------------------------------------------------------------
    @api.depends("line_ids.qty_remaining")
    def _compute_state(self):
        """Only moves between "approved" and "ordered": every other state
        is driven by the buttons."""
        for request in self:
            state = request.state or "draft"
            if state in ("approved", "ordered"):
                state = "ordered" if request._oski_fully_ordered() else "approved"
            request.state = state

    def _oski_fully_ordered(self):
        self.ensure_one()
        return bool(self.line_ids) and all(
            float_is_zero(line.qty_remaining, precision_rounding=line.product_uom_id.rounding or 0.01)
            for line in self.line_ids
        )

    @api.depends_context("uid")
    def _compute_is_approver(self):
        self.is_approver = self.env.user.has_group(APPROVER_GROUP)

    @api.depends("line_ids.purchase_line_ids.order_id")
    def _compute_purchase_orders(self):
        for request in self:
            orders = request.line_ids.purchase_line_ids.order_id
            request.purchase_order_ids = orders
            request.purchase_order_count = len(orders)

    # ------------------------------------------------------------------
    # ORM
    # ------------------------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                company = self.env["res.company"].browse(vals.get("company_id")) or self.env.company
                vals["name"] = self._oski_next_name(company)
        return super().create(vals_list)

    @api.model
    def _oski_next_name(self, company):
        """One numbering per company: the per-company sequence is created
        from the generic one on first use."""
        Sequence = self.env["ir.sequence"].sudo()
        if not Sequence.search_count([("code", "=", SEQUENCE_CODE), ("company_id", "=", company.id)]):
            template = self.env.ref("oski_purchase_request.seq_oski_purchase_request", raise_if_not_found=False)
            Sequence.create({
                "name": "Purchase Request (%s)" % company.name,
                "code": SEQUENCE_CODE,
                "prefix": template.prefix if template else "PR/%(year)s/",
                "padding": template.padding if template else 5,
                "company_id": company.id,
            })
        return Sequence.with_company(company).next_by_code(SEQUENCE_CODE) or "New"

    @api.ondelete(at_uninstall=False)
    def _unlink_only_draft_or_cancelled(self):
        if any(request.state not in ("draft", "cancelled") for request in self):
            raise UserError(self.env._("Only draft or cancelled purchase requests can be deleted."))

    # ------------------------------------------------------------------
    # checks
    # ------------------------------------------------------------------
    def _oski_check_approver(self):
        if not self.env.su and not self.env.user.has_group(APPROVER_GROUP):
            raise AccessError(self.env._("Only purchase request approvers can do this."))

    def _oski_check_state(self, states, action):
        wrong = self.filtered(lambda r: r.state not in states)
        if wrong:
            raise UserError(self.env._(
                "%(action)s is not possible for %(names)s in this status.",
                action=action, names=", ".join(wrong.mapped("name"))))

    # ------------------------------------------------------------------
    # buttons
    # ------------------------------------------------------------------
    def action_submit(self):
        self._oski_check_state(["draft"], self.env._("Submitting"))
        for request in self:
            if not request.line_ids:
                raise UserError(self.env._("Add at least one line to %s before submitting it.", request.name))
            approver = request._oski_find_approver()
            if approver:
                request.activity_schedule(
                    "mail.mail_activity_data_todo",
                    summary=self.env._("Approve purchase request %s", request.name),
                    user_id=approver.id,
                )
        self.write({"state": "submitted"})
        return True

    def _oski_find_approver(self):
        """First active internal approver of the request company, by id."""
        self.ensure_one()
        group = self.env.ref(APPROVER_GROUP)
        return self.env["res.users"].search([
            ("all_group_ids", "in", group.id),
            ("company_ids", "in", self.company_id.id),
            ("share", "=", False),
        ], order="id", limit=1)

    def _oski_close_todo(self, feedback):
        self.sudo().activity_feedback(["mail.mail_activity_data_todo"], feedback=feedback)

    def action_approve(self):
        self._oski_check_approver()
        self._oski_check_state(["submitted"], self.env._("Approving"))
        self.write({
            "state": "approved",
            "approver_id": self.env.user.id,
            "approval_date": fields.Datetime.now(),
            "refuse_reason": False,
        })
        self._oski_close_todo(self.env._("Approved"))
        return True

    def action_refuse(self):
        self._oski_check_approver()
        self._oski_check_state(["submitted", "approved"], self.env._("Refusing"))
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Refuse Purchase Request"),
            "res_model": "oski.purchase.request.refuse",
            "view_mode": "form",
            "target": "new",
            "context": {"default_request_ids": [Command.set(self.ids)]},
        }

    def _oski_do_refuse(self, reason):
        self._oski_check_approver()
        self._oski_check_state(["submitted", "approved"], self.env._("Refusing"))
        self.write({"state": "refused", "refuse_reason": reason, "approver_id": self.env.user.id})
        self._oski_close_todo(self.env._("Refused: %s", reason))
        return True

    def action_cancel(self):
        self._oski_check_state(["draft", "submitted", "approved"], self.env._("Cancelling"))
        if self.filtered(lambda r: r.state != "draft"):
            self._oski_check_approver()
        self.write({"state": "cancelled"})
        self.sudo().activity_unlink(["mail.mail_activity_data_todo"])
        return True

    def action_draft(self):
        self._oski_check_state(["refused", "cancelled"], self.env._("Resetting to draft"))
        self.write({
            "state": "draft",
            "approver_id": False,
            "approval_date": False,
            "refuse_reason": False,
        })
        return True

    # ------------------------------------------------------------------
    # RFQ creation
    # ------------------------------------------------------------------
    def action_create_rfq(self):
        self._oski_check_approver()
        if not self.env.su and not self.env.user.has_group("purchase.group_purchase_user"):
            raise AccessError(self.env._("Only purchase users can create requests for quotation."))
        self._oski_check_state(["approved"], self.env._("Creating requests for quotation"))
        lines = self.line_ids.filtered(lambda l: float_compare(
            l.qty_remaining, 0.0, precision_rounding=l.product_uom_id.rounding or 0.01) > 0)
        if not lines:
            raise UserError(self.env._("Everything requested is already ordered."))
        free_text = lines.filtered(lambda l: not l.product_id)
        if free_text:
            raise UserError(self.env._(
                "Pick a product on line %s: purchase orders need a product.",
                ", ".join(free_text.mapped("name"))))
        if lines.filtered(lambda l: not l.partner_id):
            return self._oski_vendor_wizard(lines.filtered(lambda l: not l.partner_id))
        orders = self._oski_create_rfqs(lines)
        return self._oski_orders_action(orders)

    def _oski_vendor_wizard(self, lines):
        wizard = self.env["oski.purchase.request.rfq"].create({
            "request_ids": [Command.set(self.ids)],
            "line_ids": [Command.create({"request_line_id": line.id}) for line in lines],
        })
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Choose Vendors"),
            "res_model": "oski.purchase.request.rfq",
            "res_id": wizard.id,
            "view_mode": "form",
            "target": "new",
        }

    def _oski_create_rfqs(self, lines):
        PurchaseOrder = self.env["purchase.order"]
        PurchaseLine = self.env["purchase.order.line"]
        orders = PurchaseOrder
        groups = {}
        for line in lines:
            groups.setdefault((line.partner_id, line.company_id), self.env["oski.purchase.request.line"])
            groups[(line.partner_id, line.company_id)] |= line
        for (partner, company), group_lines in groups.items():
            order = PurchaseOrder.search([
                ("partner_id", "=", partner.id),
                ("company_id", "=", company.id),
                ("state", "=", "draft"),
                ("order_line.oski_request_line_id", "!=", False),
            ], order="id", limit=1)
            names = group_lines.request_id.mapped("name")
            if order:
                origin = [o.strip() for o in (order.origin or "").split(",") if o.strip()]
                missing = [n for n in names if n not in origin]
                if missing:
                    order.origin = ", ".join(origin + missing)
            else:
                order = PurchaseOrder.with_company(company).create({
                    "partner_id": partner.id,
                    "company_id": company.id,
                    "origin": ", ".join(names),
                })
            for line in group_lines:
                po_line = PurchaseLine.with_company(company).create({
                    "order_id": order.id,
                    "product_id": line.product_id.id,
                    "product_qty": line.qty_remaining,
                    "product_uom_id": line.product_uom_id.id,
                    "oski_request_line_id": line.id,
                })
                po_line._compute_tax_id()
                extra = {}
                wanted = line.date_wanted or line.request_id.date_wanted
                if wanted:
                    extra["date_planned"] = fields.Datetime.to_datetime(wanted)
                if line.name and line.name != line.product_id.display_name:
                    extra["name"] = line.name
                if extra:
                    po_line.write(extra)
            orders |= order
        return orders

    def _oski_orders_action(self, orders):
        action = self.env["ir.actions.act_window"]._for_xml_id("purchase.purchase_rfq")
        if len(orders) == 1:
            action.update({"views": [(False, "form")], "view_mode": "form", "res_id": orders.id})
        else:
            action["domain"] = [("id", "in", orders.ids)]
        action["context"] = {}
        return action

    def action_view_purchase_orders(self):
        self.ensure_one()
        return self._oski_orders_action(self.purchase_order_ids)
