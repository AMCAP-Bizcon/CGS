from odoo import api, fields, models
from odoo.addons.cgs.models.queue_job_tracker_mixin import DONE, NOTHING2DO

class AccountInvoiceSend(models.TransientModel):
    _inherit = "account.invoice.send"

    sending_invoices = fields.Boolean()
    queued = fields.Boolean(compute="compute_queued")
    invalid = fields.Boolean(compute="compute_queued")
    invoice_count = fields.Integer(compute="compute_invoice_count")
    sent_invoice_count = fields.Integer(compute="compute_invoice_count")
    sent_invoice_names = fields.Char(compute="compute_invoice_count")
    queue_job_tracker_id = fields.Many2one("send.invoice.background.job")

    @api.model
    def default_get(self, fields):
        res = super().default_get(fields)
        # No print by default while sending in bulk.
        if res.get("is_print") and len(res.get("invoice_ids", [])) > 1:
            res["is_print"] = False
        tracker = self.env.get("send.invoice.background.job")
        if tracker is not None:
            sending_invoices = tracker.search(
                [
                    ("create_uid", "=", self.env.uid),
                    ("state", "in", ("started", "in-progress")),
                ],
                limit=1,
            )
        else:
            sending_invoices = False
        res["sending_invoices"] = bool(sending_invoices)
        return res


    @api.depends("invoice_count", "is_email", "is_print")
    def compute_queued(self):
        for record in self:
            record.queued = record.is_email and record.invoice_count > 1
            record.invalid = record.is_print and record.queued

    @api.depends("invoice_ids")
    def compute_invoice_count(self):
        for record in self:
            record.invoice_count = len(record.invoice_ids)
            sent_inv = record.invoice_ids.filtered("last_sent_date")
            record.sent_invoice_count = len(sent_inv)
            record.sent_invoice_names = ", ".join(
                sent_inv.mapped("name")[:10]
                + (["..."] if record.sent_invoice_count > 10 else [])
            )

    def _send_email_bridge(self, invoice, mark_invoice_as_sent=False):
        super(
            AccountInvoiceSend, self.with_context(active_ids=invoice.ids, **invoice._prepare_invoice_email_context())
        )._send_email()
        # handle the default behavior for `mark_invoice_as_sent`
        # on our own when the invoice is being sent in the background.
        if mark_invoice_as_sent:
            invoice.sudo().write(
                {"is_move_sent": True, "last_sent_date": fields.Datetime.now()}
            )
        self.queue_job_tracker_id.sent_account_move_ids += invoice

    def _send_email(self):
        mark_invoice_as_sent = self.env.context.get("mark_invoice_as_sent")

        if self.queued:
            self.queue_job_tracker_id = self.env["send.invoice.background.job"].create(
                {"account_move_ids": [fields.Command.set(self.invoice_ids.ids)]}
            )
            # Reset mark_invoice_as_sent and use a parameter so we can set the
            # invoices to send when the email is actually sent.
            self = self.with_context(
                mark_invoice_as_sent=False,
                queue_job_tracker=self.queue_job_tracker_id,
            )
            for invoice in self.invoice_ids:
                self.with_company(invoice.company_id).with_delay(
                    description=f"Sending '{invoice.name}' by email to {invoice.display_name}",
                    identity_key=f"{invoice._name}({invoice.id})._send_email_bridge_(mark_invoice_as_sent={mark_invoice_as_sent})",
                    channel=self.queue_job_tracker_id.queue_job_channel,
                )._send_email_bridge(invoice, mark_invoice_as_sent)
            return
        # when we select one single invoice from the list the context is not loaded, so we need to load it here.
        if len(self.invoice_ids) == 1 and not self.env.context.get("access_token"):
            super(AccountInvoiceSend, self.with_context(**self.invoice_ids._prepare_invoice_email_context()))._send_email()
        else:
            super()._send_email()
            
        if self.is_email and mark_invoice_as_sent:
            self.invoice_ids.sudo().write(
                {"last_sent_date": fields.Datetime.now()}
            )

    def send_and_print_action(self):
        res = super().send_and_print_action()
        # redirect to the tracker if the sending is being done in the background.
        if self.queue_job_tracker_id:
            return self.queue_job_tracker_id.get_access_action()
        return res


class SendInvoiceBackgroundJob(models.Model):
    _name = "send.invoice.background.job"
    _inherit = "queue.job.tracker.mixin"
    _description = "Invoice Sending Tracking"

    account_move_ids = fields.Many2many(
        "account.move",
        string="Invoices",
        relation="sending_invoice_tracking_rel",
        column1="tracker_id",
        column2="invoice_id",
    )
    account_move_count = fields.Integer(compute="compute_account_move_count", compute_sudo=True)
    sent_account_move_ids = fields.Many2many(
        "account.move",
        string="Sent Invoices",
        relation="sent_invoice_tracking_rel",
        column1="tracker_id",
        column2="invoice_id",
    )
    sent_account_move_count = fields.Integer(compute="compute_account_move_count", compute_sudo=True)
    unsent_account_move_count = fields.Integer(compute="compute_account_move_count", compute_sudo=True)

    @api.depends("account_move_ids", "sent_account_move_ids")
    def compute_state(self):
        super().compute_state()
        for record in self:
            if record.state in (NOTHING2DO, DONE) and record.unsent_account_move_count and not record.action_required:
                record.action_required = True

    @api.depends("account_move_ids", "sent_account_move_ids")
    def compute_account_move_count(self):
        for record in self:
            record.account_move_count = len(record.account_move_ids)
            record.sent_account_move_count = len(record.sent_account_move_ids)
            record.unsent_account_move_count = (
                record.account_move_count - record.sent_account_move_count
            )

    def get_account_move_action(self, domain=None, context=None):
        action = self.env.ref("account.action_move_out_invoice_type").read()[0]
        if domain is not None:
            action["domain"] = domain
        if context is not None:
            action["context"] = context
        return action

    def action_open_account_moves(self):
        return self.get_account_move_action(
            domain=[("id", "in", self.account_move_ids.ids)]
        )

    def action_open_sent_account_moves(self):
        return self.get_account_move_action(
            domain=[("id", "in", self.sent_account_move_ids.ids)]
        )

    def action_open_unsent_account_moves(self):
        return self.get_account_move_action(
            domain=[
                ("id", "in", (self.account_move_ids - self.sent_account_move_ids).ids)
            ]
        )

    def done_queue_jobs_message(self):
        message = f"The task of sending invoices has been completed."
        if self.action_required:
            message += "\nOne or more tasks have failed; please check them."
        return message
