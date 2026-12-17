# -*- coding: utf-8 -*-
from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError
from odoo.tools import float_is_zero


class OskiPurchaseRequestLine(models.Model):
    _name = "oski.purchase.request.line"
    _description = "Purchase Request Line"
    _order = "request_id, sequence, id"

    request_id = fields.Many2one(
        "oski.purchase.request", string="Purchase Request", required=True, index=True, ondelete="cascade")
    sequence = fields.Integer(string="Sequence", default=10)
    company_id = fields.Many2one(
        related="request_id.company_id", string="Company", store=True, index=True)
    request_state = fields.Selection(related="request_id.state", string="Request Status")
    product_id = fields.Many2one(
        "product.product", string="Product", index=True,
        domain="[('purchase_ok', '=', True), ('company_id', 'in', [False, company_id])]")
    name = fields.Char(
        string="Description", required=True, compute="_compute_name", store=True, readonly=False,
        precompute=True)
    product_qty = fields.Float(string="Quantity", digits="Product Unit", required=True, default=1.0)
    product_uom_id = fields.Many2one(
        "uom.uom", string="Unit", required=True, compute="_compute_product_uom_id",
        store=True, readonly=False, precompute=True, ondelete="restrict",
        domain="[('id', 'in', allowed_uom_ids)] if product_id else []")
    allowed_uom_ids = fields.Many2many(
        "uom.uom", string="Allowed Units", compute="_compute_allowed_uom_ids")
    date_wanted = fields.Date(
        string="Wanted Date", compute="_compute_date_wanted", store=True, readonly=False,
        precompute=True)
    partner_id = fields.Many2one(
        "res.partner", string="Vendor", compute="_compute_partner_id", store=True, readonly=False,
        domain="['|', ('company_id', '=', False), ('company_id', '=', company_id)]",
        help="Suggested from the first vendor of the product; change it before creating the RFQ.")
    purchase_line_ids = fields.One2many(
        "purchase.order.line", "oski_request_line_id", string="Purchase Order Lines",
        groups="purchase.group_purchase_user")
    qty_ordered = fields.Float(
        string="Ordered Quantity", digits="Product Unit", compute="_compute_qty_ordered", store=True,
        help="Quantity on requests for quotation and purchase orders that are not cancelled, "
             "in the unit of this line.")
    qty_remaining = fields.Float(
        string="Remaining Quantity", digits="Product Unit", compute="_compute_qty_ordered", store=True)

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env["oski.purchase.request"]._oski_is_approver():
            requests = self.env["oski.purchase.request"].browse(
                [vals["request_id"] for vals in vals_list if vals.get("request_id")])
            requests._oski_check_lines_editable()
        return super().create(vals_list)

    def write(self, vals):
        if not self.env["oski.purchase.request"]._oski_is_approver():
            if "request_id" in vals:
                raise AccessError(self.env._("Only approvers can move a line to another purchase request."))
            self.request_id._oski_check_lines_editable()
        return super().write(vals)

    def unlink(self):
        if not self.env["oski.purchase.request"]._oski_is_approver():
            self.request_id._oski_check_lines_editable()
        return super().unlink()

    def _oski_is_zero(self, qty):
        """Zero test of the unit (Odoo 20 units round with the Product Unit precision)."""
        self.ensure_one()
        if self.product_uom_id:
            return self.product_uom_id.is_zero(qty)
        return float_is_zero(qty, precision_rounding=0.01)

    # Same units as the purchase line (purchase/models/purchase_order_line.py:533-538):
    # the product's available units and the vendor unit
    @api.depends("product_id", "product_id.uom_id", "product_id.uom_ids", "product_id.extra_uom_ids",
                 "product_id.seller_ids", "product_id.seller_ids.uom_id")
    def _compute_allowed_uom_ids(self):
        for line in self:
            seller_uom = line.product_id.seller_ids.filtered(
                lambda s: s.product_id.id in {False, line.product_id.id},
            ).uom_id
            line.allowed_uom_ids = line.product_id._get_available_uoms() | seller_uom

    @api.constrains("product_id", "product_uom_id")
    def _check_oski_allowed_uom(self):
        for line in self:
            if line.product_id and line.product_uom_id and line.product_uom_id not in line.allowed_uom_ids:
                raise ValidationError(self.env._(
                    "The unit of line %(line)s must be one of the units of its product: %(units)s.",
                    line=line.name or line.product_id.display_name,
                    units=", ".join(line.allowed_uom_ids.mapped("name"))))

    def _oski_first_seller(self):
        self.ensure_one()
        if not self.product_id:
            return self.env["product.supplierinfo"]
        company = self.company_id or self.env.company
        sellers = self.product_id.with_company(company)._prepare_sellers()
        return sellers.filtered(lambda s: not s.product_id or s.product_id == self.product_id)[:1]

    @api.depends("product_id")
    def _compute_name(self):
        for line in self:
            line.name = line.product_id.display_name if line.product_id else line.name

    @api.depends("product_id")
    def _compute_product_uom_id(self):
        unit = self.env.ref("uom.product_uom_unit", raise_if_not_found=False)
        for line in self:
            if line.product_id:
                line.product_uom_id = line._oski_first_seller().uom_id or line.product_id.uom_id
            else:
                line.product_uom_id = line.product_uom_id or unit

    @api.depends("request_id.date_wanted")
    def _compute_date_wanted(self):
        for line in self:
            line.date_wanted = line.request_id.date_wanted or line.date_wanted

    @api.depends("product_id", "company_id")
    def _compute_partner_id(self):
        for line in self:
            if line.product_id:
                line.partner_id = line._oski_first_seller().partner_id
            else:
                line.partner_id = line.partner_id

    @api.depends(
        "product_qty", "product_uom_id",
        "purchase_line_ids.product_qty", "purchase_line_ids.uom_id",
        "purchase_line_ids.order_id.state",
    )
    def _compute_qty_ordered(self):
        for line in self:
            ordered = 0.0
            for po_line in line.sudo().purchase_line_ids:
                if po_line.order_id.state == "cancel":
                    continue
                if po_line.uom_id and line.product_uom_id and po_line.uom_id != line.product_uom_id:
                    ordered += po_line.uom_id._compute_quantity(po_line.product_qty, line.product_uom_id)
                else:
                    ordered += po_line.product_qty
            line.qty_ordered = ordered
            line.qty_remaining = max(line.product_qty - ordered, 0.0)
