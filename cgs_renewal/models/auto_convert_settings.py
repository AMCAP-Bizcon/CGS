from odoo import api, fields, models
from odoo.osv.expression import AND


class SaleOrder(models.Model):
    _inherit = "sale.order"

    due_date = fields.Date(copy=False)
    date_to_auto_convert = fields.Date(
        compute="_compute_date_to_auto_convert",
        string="Date to convert to Order",
        help="This date indicates when the quote will convert to an order whether it has been confirmed or not by the client.  If the client confirms a Proforma early, this date may still be out in the future to align with the renewal timing for invoicing purposes.",
    )

    @api.depends("due_date", "proforma_invoice_id.due_date")
    def _compute_date_to_auto_convert(self):
        for order in self:
            order.date_to_auto_convert = order.proforma_invoice_id.due_date or order.due_date

    def get_renewals_quotes_for_auto_convert(
        self, additional_domain=None, offset=0, limit=None, order=None, count=False
    ):
        """Get the renewal quotes that need auto-convert.

        Interface for the auto-convert process.

        :param additional_domain: :ref:`A search domain <reference/orm/domains>`
                                   to add to search for renewal quotes for auto-convert.

        Params from `model.search` method.
        :param int offset: number of results to ignore (default: none)
        :param int limit: maximum number of records to return (default: all)
        :param str order: sort string
        :param bool count: if True, only counts and returns the number of matching records (default: False)

        :rtype: sale.order recordset if count=False else int
        :returns: at most ``limit`` records matching the search criteria.

        """
        base_domain = [
            ("auto_created", "=", True),
            ("need_proforma", "=", False),
            ("proforma_invoice_id", "=", False),
            ("due_date", "<=", fields.Date.today()),
            ("state", "in", ("draft", "sent")),
            # Exclude quotes that were included in a proforma, even if they are no longer linked.
            ("auto_proforma", "=", False),
        ]
        domain = AND([additional_domain or [], base_domain])
        return self.search(domain, offset=offset, limit=limit, order=order, count=count)

    def _auto_convert_renewal_quote(self, no_invoice=False, no_send=False):
        """Convert renewal quote to order.

        :param bool no_invoice: if True, no invoice is created (default: False)
        :param bool no_send: if True, no email is sent (default: False)
        """
        if self.state not in ("draft", "sent"):
            return

        if self.partner_webhook_url:
            self.write({
                'partner_order_id': 'req_' + self.name
            })

        self.with_context(handle_action_required=True).action_confirm()

        if (
            not no_invoice
            and self.ordered_for_id.implied_renewal_billing_method_id
            != self.env.ref("cgs.billing_method_manual_invoice")
            and self.ordered_for_id.implied_renewal_billing_method_id
            != self.env.ref("cgs.billing_method_in_arrears")
        ):
            to_send = self._create_invoices()
            # TODO: send invoice email here.
            # if not no_send:
            #     to_send.send_invoice_mail()
        # TODO: do we need to send confirmed orders if no_invoice=True?


class CgsProformaInvoice(models.Model):
    _inherit = "cgs.proforma.invoice"

    def get_renewals_proforma_for_auto_convert(
        self, additional_domain=None, offset=0, limit=None, order=None, count=False
    ):
        """Get the renewal proforma invoice that need auto-convert.

        Interface for the renewals process.

        :param additional_domain: :ref:`A search domain <reference/orm/domains>`
                                   to add to search for renewal proforma invoices.

        Params from `model.search` method.
        :param int offset: number of results to ignore (default: none)
        :param int limit: maximum number of records to return (default: all)
        :param str order: sort string
        :param bool count: if True, only counts and returns the number of matching records (default: False)

        :rtype: sale.order recordset if count=False else int
        :returns: at most ``limit`` records matching the search criteria.

        """
        base_domain = [
            ("auto_renewal", "=", True),
            ("due_date", "<=", fields.Date.today()),
            "|",
            ("state", "in", ("posted", "sent")),
            # Include confirmed proforma invoices with no converted quotes.
            "&",
            ("state", "=", "confirmed"),
            ("order_ids.state", "in", ("draft", "sent")),
        ]
        domain = AND([additional_domain or [], base_domain])
        return self.search(domain, offset=offset, limit=limit, order=order, count=count)

    def _auto_convert_renewal_proforma(self, no_invoice=False, no_send=False):
        """Convert renewal proforma invoice to order.

        :param bool no_invoice: if True, no invoice is created (default: False)
        :param bool no_send: if True, no email is sent (default: False)
        """
        create_invoice = (
            not no_invoice
            and self.account_id.implied_renewal_billing_method_id
            != self.env.ref("cgs.billing_method_manual_invoice")
            and self.account_id.implied_renewal_billing_method_id
            != self.env.ref("cgs.billing_method_in_arrears")
        )
        self.with_context(handle_action_required=True).action_unconfirm(create_invoice=create_invoice)
        # TODO: do we need to send confirmed proformas?


class ResPartner(models.Model):
    _inherit = "res.partner"

    def _prepare_renewal_quote(self, subscription, default=None):
        res = super()._prepare_renewal_quote(subscription, default)
        res["due_date"] = self._get_due_date(
            res["validity_date"], subscription._is_ar()
        )
        return res

    def _prepare_renewal_proforma(self, quotes, partner_id, default=None):
        res = super()._prepare_renewal_proforma(quotes, partner_id, default)
        res["due_date"] = min(quotes.mapped("due_date"))
        return res


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    def _create_fulfillment(self):
        res = super()._create_fulfillment()
        if (
            self.env.context.get("handle_action_required")
            and self.fulfillment_workflow_id.action_required_reason_id
            and self.fulfillment_workflow_id.action_required_reason_id
            == self.env.ref("cgs_fulfillment.AR_reason_payment_req")
            and self.account_id.implied_ar_pre_payment_required
            != self.env.ref("cgs.ar_prepayment_required_yes")
        ):
            self.fulfillment_workflow_id._get_subtask().message_post(
                body="The total cost of this filing exceeds the threshold set in the Account Settings for “AR Prepayment Required”"
            )
        # If auto-convert.
        if self.env.context.get("handle_action_required") and self.order_id.partner_webhook_url:
            self._send_renewal_webhook()
        return res

    def _send_renewal_webhook(self):
        fulfillment_workflow = self.fulfillment_workflow_id or None
        if fulfillment_workflow:
            fulfillment_workflow.send_notification_to_partner(event='order-confirmed')
            if fulfillment_workflow.order_id.external_status == 'Complete':
                fulfillment_workflow.send_notification_to_partner(event='complete')