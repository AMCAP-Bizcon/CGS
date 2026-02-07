# -*- coding: utf-8 -*-
import json

from odoo import api, fields, models
from odoo.exceptions import UserError


class CgsProformaInvoice(models.Model):
    _name = "cgs.proforma.invoice"
    _inherit = ["portal.mixin", "mail.thread", "mail.activity.mixin"]
    _description = "Proforma Invoice"
    _order = "sequence"
    _check_company_auto = True

    # Field definitions.
    sequence = fields.Integer()
    name = fields.Char(
        string="Proforma #",
        required=True,
        copy=False,
        readonly=True,
        index=True,
        default=lambda self: "New",
    )
    account_id = fields.Many2one(
        "res.partner",
        required=True,
        check_company=True,
        domain="[('cgs_type', '!=', 'account'), ('company_id', 'in', (False, company_id))]",
        readonly=True,
    )
    partner_id = fields.Many2one(
        "res.partner",
        required=True,
        string="Customer",
        check_company=True,
        domain="[('cgs_type', '!=', 'contact'), ('company_id', 'in', (False, company_id)), ('parent_id', '=', account_id)]",
        readonly=True,
        tracking=1,
    )
    entity_names = fields.Char(compute="_compute_totals", store=True)
    service_name = fields.Char(compute="_compute_totals", store=True)
    create_date = fields.Datetime(string="Proforma Date", readonly=True)
    last_sent_date = fields.Datetime(
        tracking=5,
        states={
            "unconfirmed": [("readonly", True)],
            "confirmed": [("readonly", True)],
            "cancel": [("readonly", True)],
        },
    )
    due_date = fields.Date(
        tracking=6,
        default=lambda self: fields.Date.add(fields.Date.today(), months=1),
        states={
            "unconfirmed": [("readonly", True)],
            "confirmed": [("readonly", True)],
            "cancel": [("readonly", True)],
        },
    )
    pricelist_id = fields.Many2one(
        "product.pricelist",
        check_company=True,
        domain="[('company_id', 'in', (False, company_id))]",
        readonly=True,
        tracking=6,
    )
    currency_id = fields.Many2one(
        "res.currency",
        states={
            "unconfirmed": [("readonly", True)],
            "confirmed": [("readonly", True)],
            "cancel": [("readonly", True)],
        },
    )
    total_expedite_cost = fields.Monetary(
        compute="_compute_totals", string="Expedite Cost", store=True
    )
    total_service_fee = fields.Monetary(
        compute="_compute_totals", string="Service Fee", store=True
    )
    total_base_cost = fields.Monetary(
        compute="_compute_totals", string="Base Cost", store=True
    )
    amount_untaxed = fields.Monetary(
        string="Untaxed Amount", store=True, compute="_compute_totals", tracking=5
    )
    tax_totals_json = fields.Char(compute="_compute_tax_totals_json")
    amount_tax = fields.Monetary(string="Taxes", store=True, compute="_compute_totals")
    amount_total = fields.Monetary(
        string="Total", store=True, compute="_compute_totals", tracking=4
    )
    amount_undiscounted = fields.Float(
        "Amount Before Discount", compute="_compute_amount_undiscounted", digits=0
    )
    user_id = fields.Many2one(
        "res.users",
        string="Account Manager",
        index=True,
        tracking=2,
        domain=lambda self: f"[('groups_id', '=', {self.env.ref('sales_team.group_sale_salesman').id}), ('share', '=', False), ('company_ids', '=', company_id)]",
        states={
            "unconfirmed": [("readonly", True)],
            "confirmed": [("readonly", True)],
            "cancel": [("readonly", True)],
        },
    )
    company_id = fields.Many2one(
        "res.company",
        required=True,
        readonly=True,
        index=True,
        default=lambda self: self.env.company,
    )
    state = fields.Selection(
        [
            ("posted", "Posted"),
            ("sent", "Sent"),
            ("unconfirmed", "Closed Unconfirmed"),
            ("confirmed", "Closed Confirmed"),
            ("cancel", "Cancelled"),
        ],
        string="Status",
        readonly=True,
        copy=False,
        index=True,
        tracking=3,
        default="posted",
    )
    order_ids = fields.One2many(
        "sale.order",
        "proforma_invoice_id",
        required=True,
        domain="[('state', 'in', ('draft', 'sent')), ('amount_total', '>', 0), ('proforma_invoice_id', '=', False)]",
        states={
            "unconfirmed": [("readonly", True)],
            "confirmed": [("readonly", True)],
            "cancel": [("readonly", True)],
        },
    )
    order_line = fields.One2many("sale.order.line", compute="_compute_lines")

    # Technical fields.
    invoice_ids = fields.One2many("account.move", "proforma_invoice_id", readonly=True)
    proforma_html = fields.Html(readonly=True)
    date_confirmed = fields.Date(
        readonly=True,
        copy=False,
        help="This date indicates when the quote was confirmed by the client, typically as part of a Proforma.",
    )

    # Compute Methods

    @api.depends(
        "order_ids.entity_id.name",
        "order_ids.order_line.product_template_id.name",
        "order_ids.order_line.product_template_id.name",
        "order_ids.order_line.product_uom_qty",
        "order_ids.order_line.price_subtotal",
        "order_ids.order_line.price_tax",
        "order_ids.order_line.expedite_cost",
        "order_ids.order_line.service_fee",
        "order_ids.order_line.base_cost",
    )
    def _compute_totals(self):
        def build_name(names):
            return (
                f"{names[0]}{' (Multiple)' if len(names) > 1 else ''}" if names else ""
            )

        for record in self:
            if record.state == "cancel":
                continue
            record.entity_names = build_name(record.order_ids.entity_id.mapped("name"))
            record.service_name = build_name(
                record.order_line.product_template_id.mapped("name")
            )
            amount_untaxed = amount_tax = expedite_cost = service_fee = base_cost = 0.0
            for line in record.order_line:
                amount_untaxed += line.price_subtotal
                amount_tax += line.price_tax
                expedite_cost += line.expedite_cost
                service_fee += line.service_fee
                base_cost += line.base_cost
            record.update(
                {
                    "total_base_cost": base_cost,
                    "total_service_fee": service_fee,
                    "total_expedite_cost": expedite_cost,
                    "amount_untaxed": amount_untaxed,
                    "amount_tax": amount_tax,
                    "amount_total": amount_untaxed + amount_tax,
                }
            )

    @api.depends("order_ids", "state")
    def _compute_lines(self):
        for record in self:
            record.order_line = (
                False if record.proforma_html else record._get_order_lines()
            )

    def _get_order_lines(self):
        """Get all quotes lines excluding repeated sections and line with quantity = 0"""
        return self.order_ids.order_line.filtered_domain([
                ("state", "!=", "cancel"),
                ("display_type", "=", False),
                ("product_uom_qty", "!=", 0),
            ])

    @api.depends_context("lang")
    @api.depends(
        "order_ids.order_line.product_uom_qty",
        "order_ids.order_line.tax_id",
        "order_ids.order_line.price_unit",
        "amount_total",
        "amount_untaxed",
    )
    def _compute_tax_totals_json(self):
        def compute_taxes(order_line):
            price = order_line.price_unit * (1 - (order_line.discount or 0.0) / 100.0)
            order = order_line.order_id
            return order_line.tax_id._origin.compute_all(
                price,
                order.currency_id,
                order_line.product_uom_qty,
                product=order_line.product_id,
                partner=order.partner_shipping_id,
            )

        account_move = self.env["account.move"]
        for record in self:
            tax_lines_data = (
                account_move._prepare_tax_lines_data_for_totals_from_object(
                    record.order_line, compute_taxes
                )
            )
            tax_totals = account_move._get_tax_totals(
                record.partner_id,
                tax_lines_data,
                record.amount_total,
                record.amount_untaxed,
                record.currency_id,
            )
            record.tax_totals_json = json.dumps(tax_totals)

    def _compute_amount_undiscounted(self):
        for record in self:
            total = 0.0
            for line in record.order_line:
                total += (
                    (line.price_subtotal * 100) / (100 - line.discount)
                    if line.discount != 100
                    else (line.price_unit * line.product_uom_qty)
                )
            record.amount_undiscounted = total

    # Internal methods

    def get_tax_totals_json(self):
        self.ensure_one()
        return json.loads(self.tax_totals_json)

    def save_point_html(self):
        # report = self.env.ref("cgs_proforma_invoice.action_report_proforma_invoice")
        view = self.env.ref("cgs_proforma_invoice.proforma_invoice_details")
        return view._render({"object": self}, minimal_qcontext=True)
        # return report._render_qweb_html(self.ids)[0]

    # ORM Methods

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            # Get the default company from the Account.
            if "company_id" not in vals and "account_id" in vals:
                vals["company_id"] = (
                    self.env["res.partner"].browse(vals["account_id"]).company_id.id
                )
            if "company_id" in vals:
                self = self.with_company(vals["company_id"])
            if vals.get("name") in (None, "New"):
                vals["name"] = (
                    self.env["ir.sequence"].next_by_code("cgs.proforma.invoice")
                    or "New"
                )
        result = super().create(vals_list)
        return result

    def write(self, vals):
        state = vals.get("state")
        if state:
            if state == "cancel":
                vals["proforma_html"] = self.save_point_html()
                vals["order_ids"] = [fields.Command.set([])]
        return super().write(vals)

    # Portal mixing methods

    def has_to_be_accepted(self):
        return self.state in ("posted", "sent") and self.amount_total

    def _compute_access_url(self):
        super()._compute_access_url()
        for record in self:
            record.access_url = "/my/proforma_invoices/%s" % (record.id)

    def _get_report_base_filename(self):
        return self.display_name

    # Onchange and method for UX

    @api.onchange("order_ids")
    def onchange_order_ids(self):
        canceled_orders = self.order_ids.filtered_domain(
            ["|", ("state", "=", "cancel"), ("amount_total", "<=", 0)]
        )
        if canceled_orders:
            self.order_ids -= canceled_orders
        if not self.partner_id:
            self.partner_id = self.order_ids.partner_invoice_id
        if not self.account_id:
            self.account_id = self.partner_id.parent_id
        self.company_id = self.order_ids.company_id[:1]
        if not self.pricelist_id:
            self.pricelist_id = self.order_ids.pricelist_id[:1]
        if not self.currency_id:
            self.currency_id = self.order_ids.currency_id[:1]
        if not self.user_id:
            self.user_id = self.order_ids.user_id[:1]
        self._compute_totals()
        if canceled_orders:
            return {
                "warning": {
                    "title": "Error",
                    "message": f"Canceled quotes where excluded from the Proforma Invoice: {canceled_orders.mapped('display_name')}",
                }
            }

    # Action Methods

    def action_send(self):
        # TODO: Update this code when we need to implement proforma send email via UI
        self.state = "sent"
        self.last_sent_date = fields.Datetime.now()

    def action_confirm(self, confirm_orders=True, create_invoice=True):
        self.filtered_domain([("state", "in", ("sent", "posted"))]).write({"state": "confirmed", "date_confirmed": fields.Date.today()})
        self._action_close(confirm_orders, create_invoice)

    def action_unconfirm(self, confirm_orders=True, create_invoice=True):
        self.filtered_domain([("state", "in", ("sent", "posted"))]).state = "unconfirmed"
        self._action_close(confirm_orders, create_invoice)

    def _action_close(self, confirm_orders=True, create_invoice=True):
        if confirm_orders:
            for order in self.order_ids.filtered_domain(
                [("state", "in", ("draft", "sent"))]
            ):
                order.action_confirm()
            if create_invoice:
                for record in self:
                    record.create_invoice()
        # TODO: Send the notification email.
        # proforma_invoice_sudo._send_order_confirmation_mail()
        #
        # pdf = request.env.ref('sale.action_report_saleorder').with_user(SUPERUSER_ID)._render_qweb_pdf([order_sudo.id])[0]
        #
        # _message_post_helper(
        #     'sale.order', order_sudo.id, _('Order signed by %s') % (name,),
        #     attachments=[('%s.pdf' % order_sudo.name, pdf)],
        #     **({'token': access_token} if access_token else {}))

    def action_cancel(self):
        self.state = "cancel"

    def _get_context_for_reporting_progress(self, final_step=False):
        orders = self.order_ids.filtered_domain([("state", "not in", ("cancel",))])
        pending_orders = orders.filtered_domain([("state", "in", ("draft", "sent"))])
        processed_orders = orders - pending_orders
        if pending_orders:
            progress_report = f"Converting quotes: {len(processed_orders)}/{len(orders)}"
        else:
            progress_report = f"Converted quotes: {len(processed_orders)}/{len(orders)}"
            if final_step:
                progress_report += f"<br/>Confirmed proformas: {len(self)}/{len(self)}"
                progress_report += f"<br/>Setting up background tasks for invoice creation..."
            else:
                progress_report += f"<br/>Confirming proformas: {len(self)}/{len(self)}"
        return {
            'processed_ids': list(processed_orders),
            'execution_info': {
                'unfinished': not final_step,
                'progress': len(processed_orders)/(len(orders) + (0 if final_step else 1)),
                'progress_report': progress_report,
            }
        }

    # For UI progressive button action use.
    def action_create_invoice(self, confirm_orders=True, create_invoice=True):
        """
        Confirms pending sales orders and creates background jobs for invoice generation.

        Process:
        1. Confirms draft/sent orders linked to the proforma invoice(s)
        2. Updates proforma state to 'confirmed' (for 'sent'/'posted' records only)
        3. Creates background jobs for async invoice generation
        4. Returns action to display the created jobs

        Returns:
            dict: Action dictionary to open the background job view
        """
        # Confirm all draft/sent orders
        if confirm_orders:
            orders_to_confirm = self.order_ids.filtered_domain([("state", "in", ("sent", "draft"))])
            for order in orders_to_confirm:
                order.action_confirm()
                return {
                    "type": "ir.actions.client",
                    "context": self._get_context_for_reporting_progress()
                }

        # Update proforma state to 'confirmed' for eligible records
        confirmable_proformas = self.filtered_domain([("state", "in", ("sent", "posted"))])
        if confirmable_proformas:
            confirmable_proformas.write({
                "state": "confirmed",
                "date_confirmed": fields.Date.today()
            })

        if create_invoice:
            # Create background jobs for invoice generation (one per proforma)
            inv_job_vals = [
                {"sale_order_ids": [fields.Command.set(record.order_ids.ids)], "proforma_invoice_id": record.id}
                for record in self
            ]
            inv_jobs = self.env["create.invoice.background.job"].create(inv_job_vals)
    
            # Return action to display created jobs
            res = self.env.ref("cgs.act_open_create_invoice_background_job_view").read()[0]
            res.update(
                domain=[("id", "in", inv_jobs.ids)],
                context=self._get_context_for_reporting_progress(final_step=True),
            )
            return res

    def create_invoice(self):
        self.ensure_one()
        self = self.with_context(default_proforma_invoice_id=self.id)
        self.order_ids._create_invoices(final=True)
        self.invalidate_cache(["invoice_ids"], self.ids)
        return self.invoice_ids

    def view_quotes(self):
        action = self.env.ref("sale.action_quotations_with_onboarding").read()[0]
        action["domain"] = [("proforma_invoice_id", "in", self.ids)]
        action["context"] = {}  # Remove the default filters.
        return action

    def preview_proforma_invoice(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_url",
            "target": "new",
            "url": self.get_portal_url(),
        }

    @api.returns('mail.message', lambda value: value.id)
    def message_post(self, **kwargs):
        if self.env.context.get('mark_so_as_sent'):
            vals = {'last_sent_date': fields.Datetime.now()}
            if self.state == 'posted':
                vals['state'] = 'sent'
            self.write(vals)
        return super(CgsProformaInvoice, self).message_post(**kwargs)

class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'
    show_remove_quote_button = fields.Boolean(compute='_compute_show_remove_quote_button', default=False)

    def _compute_show_remove_quote_button(self):
        for line in self:
            line.show_remove_quote_button = (line.order_id.proforma_invoice_id
                                             and line.order_id.proforma_invoice_id.state not in ['confirmed', 'unconfirmed'])

    def action_remove_quote_button(self):
        self.order_id.proforma_invoice_id.order_ids -= self.order_id
        return {
            'type': 'ir.actions.client',
            'tag': 'reload'
        }

class CreateInvoiceBackgroundJob(models.Model):
    _inherit = 'create.invoice.background.job'

    proforma_invoice_id = fields.Many2one("cgs.proforma.invoice")

    def create_invoices(self):
        if self.proforma_invoice_id:
            self = self.with_context(default_proforma_invoice_id=self.proforma_invoice_id.id)
        return super(CreateInvoiceBackgroundJob, self).create_invoices()