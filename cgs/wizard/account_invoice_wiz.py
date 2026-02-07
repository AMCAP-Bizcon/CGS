import logging

from psycopg2.errors import SerializationFailure

from odoo import api, exceptions, fields, models
from odoo.tools import groupby
from odoo.addons.queue_job import identity_exact
from odoo.addons.cgs.models.queue_job_tracker_mixin import DONE, NOTHING2DO

_logger = logging.getLogger(__name__)


class SaleAdvancePaymentInv(models.TransientModel):
    _inherit = "sale.advance.payment.inv"

    grouped = fields.Boolean(
        default=True,
        help="How to invoice the selected orders: \n"
        "True: create one invoice per customer by grouping all its orders.\n"
        "False: create one invoice per order.",
    )
    queued = fields.Boolean()
    invoice_count = fields.Integer()
    invoiceable_line_count = fields.Integer()
    creating_invoices = fields.Boolean()

    @api.model
    def default_get(self, fields):
        res = super().default_get(fields)
        sale_orders = self.env["sale.order"].browse(self._context.get("active_ids", []))
        if res.get("grouped"):
            invoice_count = len(sale_orders.partner_invoice_id)
        else:
            invoice_count = len(sale_orders)
        tracker = self.env.get("create.invoice.background.job")
        if tracker is not None:
            creating_invoices = tracker.search(
                [
                    ("create_uid", "=", self.env.uid),
                    ("state", "in", ("started", "in-progress")),
                ],
                limit=1,
            )
        else:
            creating_invoices = False
        invoiceable_line_count = len(sale_orders.order_line.filtered("qty_to_invoice"))
        res.update(
            invoice_count=invoice_count,
            invoiceable_line_count=invoiceable_line_count,
            queued=invoiceable_line_count >= 80,
            creating_invoices=bool(creating_invoices)
        )
        return res

    @api.onchange("grouped")
    def _onchange_grouped(self):
        sale_orders = self.env["sale.order"].browse(self._context.get("active_ids", []))
        if self.grouped:
            self.invoice_count = len(sale_orders.partner_invoice_id)
        else:
            self.invoice_count = len(sale_orders)

    def create_invoices(self):
        # Get the values to prevent losing them on `cr.rollback`
        grouped = self.grouped
        final = self.deduct_down_payments
        if not self.queued:
            try:
                return super(SaleAdvancePaymentInv, self.with_context(one_invoice_per_so=not self.grouped)).create_invoices()
            except SerializationFailure as e:
                if self.advance_payment_method == 'delivered':
                    _logger.exception("Failed to create invoices: %s", e)
                    _logger.info("Falling back to create the invoices using queue jobs.")
                    self.env.cr.rollback()
                else:
                    raise exceptions.ValidationError(
                        "Unable to create invoices due to simultaneous actions. Please wait a few minutes and try again."
                    )
        res = self.env["create.invoice.background.job"].create(
            {
                "sale_order_ids": [
                    fields.Command.set(self._context.get("active_ids", []))
                ],
                "grouped": grouped,
                "final": final,
            }
        )
        if self.env.context.get("open_invoices"):
            return res.get_access_action()
        return {"type": "ir.actions.act_window_close"}


class CreateInvoiceBackgroundJob(models.Model):
    _name = "create.invoice.background.job"
    _inherit = "queue.job.tracker.mixin"
    _description = "Invoice Creation Tracking"

    sale_order_ids = fields.Many2many("sale.order")
    sale_order_count = fields.Integer(compute="compute_sale_order_count", compute_sudo=True)
    grouped = fields.Boolean(default=True)
    final = fields.Boolean(default=True)
    account_move_ids = fields.Many2many("account.move", string="Invoices")
    account_move_count = fields.Integer(compute="compute_account_move_count", compute_sudo=True)
    expected_account_move_count = fields.Integer()

    @api.depends("expected_account_move_count", "account_move_ids")
    def compute_state(self):
        super().compute_state()
        for record in self:
            if record.state in (NOTHING2DO, DONE) and record.expected_account_move_count > record.account_move_count and not record.action_required:
                record.action_required = True

    @api.depends("sale_order_ids")
    def compute_sale_order_count(self):
        for record in self:
            record.sale_order_count = len(record.sale_order_ids)

    @api.depends("account_move_ids")
    def compute_account_move_count(self):
        for record in self:
            record.account_move_count = len(record.account_move_ids)

    @api.model_create_multi
    def create(self, vals_list):
        res = super().create(vals_list)
        for record in res:
            record.with_context(queue_job_tracker=record).with_delay(
                description=f"Create Jobs for creating invoices for {record.sale_order_count} orders",
                identity_key=identity_exact,
                channel=self.queue_job_channel,
                priority=5, # Set higher priority to the task to create the actual create invoices tasks.
            ).create_invoices()
        return res

    def create_invoices(self):
        sales = self.sale_order_ids.with_context(queue_job_tracker=self)
        if self.grouped:
            to_invoice = groupby(
                sales, key=lambda order: order.partner_invoice_id
            )
            expected_account_move_count = len(to_invoice)
            for partner, sale_list in to_invoice:
                sales = sales.browse([q.id for q in sale_list]).with_company(partner.company_id)
                sales.with_delay(
                    description=f"Create Invoice for: {len(sales)} orders of {partner.display_name}",
                    identity_key=identity_exact,
                    channel=self.queue_job_channel,
                )._create_invoices(final=self.final)
        else:
            for sale in sales:
                sale.with_company(sale.company_id).with_delay(
                    description=f"Create Invoice for: {sale.display_name}",
                    identity_key=identity_exact,
                    channel=self.queue_job_channel,
                )._create_invoices(final=self.final)
            expected_account_move_count = len(sales)
        self.expected_account_move_count = expected_account_move_count

    def action_open_sale_orders(self):
        action = self.env.ref("sale.action_quotations_with_onboarding").read()[0]
        action["domain"] = [("id", "in", self.sale_order_ids.ids)]
        action["context"] = {}
        return action

    def action_open_account_moves(self):
        action = self.env.ref("account.action_move_out_invoice_type").read()[0]
        action["domain"] = [("id", "in", self.account_move_ids.ids)]
        return action

    def done_queue_jobs_message(self):
        message = f"The task of creating invoices has been completed."
        if self.action_required:
            message += "\nOne or more tasks have failed; please check them."
        return message


class AccountMove(models.Model):
    _inherit = "account.move"

    @api.model_create_multi
    def create(self, vals_list):
        res = super().create(vals_list)
        job_uuid = self.env.context.get("job_uuid")
        if job_uuid:
            invoice_bojs_tracker = self.env["create.invoice.background.job"].search(
                [("queue_job_ids.uuid", "=", self.env.context.get("job_uuid"))], limit=1
            )
            if invoice_bojs_tracker:
                invoice_bojs_tracker.account_move_ids += res
        return res
