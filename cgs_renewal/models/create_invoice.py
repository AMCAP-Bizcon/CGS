import logging

from odoo import models, fields, api, exceptions
from odoo.osv.expression import AND
from odoo.addons.cgs_renewal.models.base_subscriptions import _log_error
from odoo.addons.queue_job import identity_exact

_logger = logging.getLogger(__name__)


class PaymentTransaction(models.Model):
    _inherit = "payment.transaction"

    def _check_amount_and_confirm_order(self):
        # Add payment_confirmation to the context to allow downstream logic to
        # know the order is being confirmed from a payment.
        return super(
            PaymentTransaction, self.with_context(payment_confirmation=True)
        )._check_amount_and_confirm_order()


class SaleOrder(models.Model):
    _inherit = "sale.order"

    billing_in_arrears_error = fields.Boolean(copy=False)
    billing_in_arrears_error_date = fields.Datetime(copy=False)

    def action_confirm(self, order_source=None):
        res = super().action_confirm(order_source)

        # Check multiple conditions to determine if invoice should be created automatically:
        # 1. Order was auto created by the auto-renewals process.
        # 2. Being confirmed from payment
        # 3. User is public (meaning is from a customer portal)
        # 4. Renewal billing method is not manual invoice
        if (
            self.auto_created
            and self.env.context.get("payment_confirmation")
            and self.env.user._is_public()
            and self.ordered_for_id.implied_renewal_billing_method_id
            != self.env.ref("cgs.billing_method_manual_invoice")
            and self.ordered_for_id.implied_renewal_billing_method_id
            != self.env.ref("cgs.billing_method_in_arrears")
        ):
            self._create_invoices()
        return res

    def get_orders_to_billing_in_arrears(
        self,
        additional_domain=None,
        offset=0,
        limit=None,
        order=None,
        count=False,
        max_completion_date=None,
        min_completion_date=None,
    ):
        """Get the sale orders for billing in arrears.

        :param additional_domain: :ref:`A search domain <reference/orm/domains>`
                                   to add to search for subscriptions for renewal.

        Params from `model.search` method.
        :param int offset: number of results to ignore (default: none)
        :param int limit: maximum number of records to return (default: all)
        :param str order: sort string
        :param bool count: if True, only counts and returns the number of matching records (default: False)

        :param date max_completion_date: maximal completion date to pick up.
                                           (Default first day of the current month)
        :param date min_completion_date: minimal completion date to pick up.
                                           (Default 2 months prior max_completion_date)

        :rtype: sale.order recordset if count=False else int
        :returns: at most ``limit`` records matching the search criteria.

        """
        max_completion_date = (
            fields.Datetime.to_datetime(max_completion_date)
            if max_completion_date
            else fields.Date.today().replace(day=1)
        )
        min_completion_date = min_completion_date or fields.Datetime.subtract(
            max_completion_date,
            months=int(
                self.env["ir.config_parameter"]
                .sudo()
                .get_param("cgs_renewal.min_arrears_period", 2)
            ),
        )
        base_domain = [
            ("state", "=", "sale"),
            ("external_status", "=", "Complete"),
            ("completion_timestamp", ">=", min_completion_date),
            ("completion_timestamp", "<", max_completion_date),
            (
                "billing_method_id",
                "=",
                self.env.ref("cgs.billing_method_in_arrears").id,
            ),
            ("invoice_status", "=", "to invoice"),
            ("billing_in_arrears_error", "=", False),
        ]
        domain = AND([additional_domain or [], base_domain])
        return self.search(domain, offset=offset, limit=limit, order=order, count=count)

    @property
    def _bill_on_order_orders(self):
        """Get a filtered recordset for automatically bill on order/project."""
        return self.filtered(
            lambda r: r.external_status == "Complete"
                      and r.invoice_status == "to invoice"
                      and r.billing_method_id == self.env.ref(
                "cgs.billing_method_on_order")
        )

    @api.constrains("external_status")
    def _check_external_status(self):
        """Check the requirements and trigger the bill on order/project action."""

        _logger.info(f"_check_external_status {self}")
        for record in self:
            if not record.project_id and record._bill_on_order_orders:
                record.with_delay(identity_key=identity_exact)._on_order_auto_invoices()

    def _on_order_auto_invoices(self):
        """Bill on order action.

        Handles the automatic creation of invoices for orders.
        It checks if billing on orders is enabled and attempts to
        create invoices automatically. If the invoice creation fails, it logs the
        exception and posts a message to notify users of the failure.
        """
        self.ensure_one()
        _logger.info(f"Bill on order action for order:{self.name}")
        if self._bill_on_order_orders:
            try:
                self._create_invoices()
            except exceptions.UserError as e:
                self.env.cr.rollback()
                _logger.exception(e)
                error_message = str(e)
                _log_error(
                    self,
                    title="Bill on Order failed to create the invoice automatically",
                    message_post=self.message_post,
                    error_message=error_message,
                )
        else:
            _logger.warning(f"Bill on order action skipped for order:{self.name}")


class CgsProject(models.Model):
    _inherit = "cgs.project"

    @api.constrains("status")
    def _check_external_status(self):
        """
        Validate the 'status' field of the record and take action if the condition is met.

        The method checks if the 'status' field of the record is set to "Complete". If so,
        it proceeds to retrieve the '_bill_on_orders' associated with 'order_ids'. If such
        orders exist, it schedules an action to create invoices for them using a delayed
        job mechanism.

        Raises:
            ValidationError: Raised if any validation constraint associated with this method fails.
        """
        for record in self:
            if record.status == "Complete" and record.order_ids._bill_on_order_orders:
                self.with_delay(identity_key=identity_exact)._on_project_auto_invoices()

    def _on_project_auto_invoices(self):
        """Bill on project action.

        Handles the automatic creation of invoices for orders.
        It checks if billing on orders is enabled and attempts to
        create invoices automatically. If the invoice creation fails, it logs the
        exception and posts a message to notify users of the failure.
        """
        self.ensure_one()
        _logger.info(f"Bill on order action for project:{self.name}")
        orders = self.order_ids._bill_on_order_orders
        if orders:
            try:
                orders._create_invoices()
            except exceptions.UserError as e:
                self.env.cr.rollback()
                _logger.exception(e)
                error_message = str(e)
                _log_error(
                    self,
                    title="Bill on Order failed to create the invoice automatically",
                    message_post=self.message_post,
                    error_message=error_message,
                )
        else:
            _logger.warning(f"Bill on project action skipped for project:{self.name}")
