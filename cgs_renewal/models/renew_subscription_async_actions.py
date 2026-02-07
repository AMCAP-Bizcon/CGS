import logging
import time

from odoo import models, fields, tools
from odoo.addons.cgs_renewal.models.base_subscriptions import DuplicatedSubscription, _log_error

_logger = logging.getLogger(__name__)

THIRTEEN_MINUTES = 13 * 60

LAST_RENEWAL_MONTH_CONFIG_PARAM = "cgs_renewal.last_renewal_completed_month"
LAST_FILING_MONTH_CONFIG_PARAM = "cgs_renewal.last_filing_completed_month"

PROFORMA_CRON_WAITING_LIMIT = 15


def date_to_yyyymm(value):
    return value.strftime("%Y%m")


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    def create_renewal_quotes_schedule_action(
        self,
        domain=None,
        offset=0,
        limit=None,
        order="renewal_error,last_renewal_error_date,account_id,entity_id",
        commit_on_each_item=True,
        time_limit=THIRTEEN_MINUTES,
        order_default=None,
        line_default=None,
        max_next_renewal_date=None,
        min_next_renewal_date=None,
        skip_errors=False,
        no_send=True,
    ):
        """Create renewal quotes. Method to be executed from schedule action.

        Renewals process, step #1

        Params from `model.search` method.
        :param domain: :ref:`A search domain <reference/orm/domains>`
                            to add to search for subscriptions for renewal.
        :param int offset: number of results to ignore (default: none)
        :param int limit: maximum number of records to return (default: all)
        :param str order: sort string (default: renewal_error, account_id, entity_id)
        :param bool commit_on_each_item: if True, commit on each
                                               new quote creation (default: True)
        :param int time_limit: lime limit in seconds, if the time limit is reached,
                               processing is gracefully stopped. (default 13 minutes)
        :param dict order_default: default values for renewal quote values.
        :param dict line_default: default values for renewal line values.
        :param date max_next_renewal_date: maximal next renewal date to pick up.
                                           (Default today)
        :param date min_next_renewal_date: minimal next renewal date to pick up.
                                           (Default 1st of the month from max_next_renewal_date)
        :param bool skip_errors: if True, subscriptions with errors will be skipped
                                 if False, subscriptions with errors will be reprocessed
                                 passed 24h their last modification (default: False)
        :param bool no_send: if True, no emails are sent. (default: True)
        """
        start = time.time()
        now = fields.Datetime.now()
        yesterday = fields.Datetime.subtract(now, days=1)
        to_be_renewed = self.get_subscriptions_for_renewal(
            additional_domain=domain,
            offset=offset,
            limit=limit,
            order=order,
            skip_errors=skip_errors,
            max_next_renewal_date=max_next_renewal_date,
            min_next_renewal_date=min_next_renewal_date,
        )
        count = 0
        errors = 0
        for record in to_be_renewed:
            if record.renewal_error and record.last_renewal_error_date > yesterday:
                _logger.info(
                    f'Skipping [{record.id}] "{record.name}" subscription with error.'
                )
                continue
            try:
                record.create_renewal(
                    order_default=order_default, line_default=line_default, send=not no_send
                )
                if commit_on_each_item:
                    self.env.cr.commit()
            except DuplicatedSubscription as e:
                record._log_error("Error creating renewal quote", e, next_subscription_id=e.duplicated_id, renewal_error=True)
                if commit_on_each_item:
                    _logger.exception(e)
                    self.env.cr.rollback()
                else:
                    raise e
                errors += 1
            except Exception as e:
                record._log_error(
                    "Error creating renewal quote",
                    e,
                    renewal_error=True,
                    last_renewal_error_date=fields.Datetime.now(),
                )
                if commit_on_each_item:
                    _logger.exception(e)
                    self.env.cr.rollback()
                else:
                    raise e
                errors += 1
            count += 1
            if time_limit and (time.time() - start) > time_limit:
                _logger.info(
                    f"create_renewal_quotes_schedule_action truncated, {count} quotes where processed, {errors} errors."
                )
                # trigger the same scheduled action to continue processing subscriptions
                self.env.ref(
                    "cgs_renewal.cgs_renewal_create_renewal_quotes_schedule_action"
                )._trigger()
                return
        if to_be_renewed:
            _logger.info(
                f"create_renewal_quotes_schedule_action ends successfully, {count} quotes where processed, {errors} errors."
            )
        else:
            self.env["ir.config_parameter"].set_param(
                LAST_RENEWAL_MONTH_CONFIG_PARAM, date_to_yyyymm(now)
            )
            _logger.info(
                f"create_renewal_quotes_schedule_action no renewals to create."
            )

    def compute_renewal_date_schedule_action(
        self,
        domain=None,
        offset=0,
        limit=None,
        order="account_id,entity_id",
        commit_on_each_item=True,
        time_limit=THIRTEEN_MINUTES,
        handle_stragglers=True,
    ):
        """Compute renewal date. Method to be executed from schedule action.

        Params from `model.search` method.
        :param domain: :ref:`A search domain <reference/orm/domains>`
                            to add to search for subscriptions for renewal.
        :param int offset: number of results to ignore (default: none)
        :param int limit: maximum number of records to return (default: all)
        :param str order: sort string (default: account_id, entity_id)
        :param bool commit_on_each_item: if True, commit on each
                                               new date calculation (default: True)
        :param int time_limit: lime limit in seconds, if the time limit is reached,
                               processing is gracefully stopped. (default 13 minutes)
        :param bool handle_stragglers: if True, next renewal date will be postponed if the quote was
                                       created after the expected date (default: True)
        """
        start = time.time()
        # Allow compute the next renewal date to specified subscriptions.
        to_be_renewed = self or self.get_subscriptions_need_renewal_date(
            additional_domain=domain, offset=offset, limit=limit, order=order
        )
        count = 0
        for record in to_be_renewed:
            try:
                record.compute_renewal_date(handle_stragglers)
                if commit_on_each_item:
                    self.env.cr.commit()
            except Exception as e:
                if commit_on_each_item:
                    _logger.exception(e)
                    self.env.cr.rollback()
                else:
                    raise e
            count += 1
            if time_limit and (time.time() - start) > time_limit:
                _logger.info(
                    f"compute_renewal_date_schedule_action truncated, {count} next renewal dates where calculated."
                )
                self.env.ref(
                    "cgs_renewal.cgs_renewal_compute_renewal_date_schedule_action"
                )._trigger()
                return
        _logger.info(
            f"compute_renewal_date_schedule_action ends successfully, {count} next renewal dates where calculated."
        )

    def create_ar_filing_quotes_schedule_action(
        self,
        domain=None,
        offset=0,
        limit=None,
        order="ar_filing_error,last_ar_filing_error_date,account_id,entity_id",
        commit_on_each_item=True,
        time_limit=THIRTEEN_MINUTES,
        order_default=None,
        line_default=None,
        max_next_ar_filing_date=None,
        min_next_ar_filing_date=None,
        skip_errors=False,
        no_send=True,
    ):
        """Create ar filing quotes. Method to be executed from schedule action.

        Renewals process, step #1

        Params from `model.search` method.
        :param domain: :ref:`A search domain <reference/orm/domains>`
                            to add to search for subscriptions for ar filing.
        :param int offset: number of results to ignore (default: none)
        :param int limit: maximum number of records to return (default: all)
        :param str order: sort string (default: ar_filing_error, account_id, entity_id)
        :param bool commit_on_each_item: if True, commit on each
                                               new quote creation (default: True)
        :param int time_limit: lime limit in seconds, if the time limit is reached,
                               processing is gracefully stopped. (default 13 minutes)
        :param dict order_default: default values for renewal quote values.
        :param dict line_default: default values for renewal line values.
        :param date max_next_ar_filing_date: maximal ar filing date to pick up.
                                           (Default today)
        :param date min_next_ar_filing_date: minimal ar filing date to pick up.
                                           (Default 1st of the month from max_next_ar_filing_date)
        :param bool skip_errors: if True, subscriptions with errors will be skipped
                                 if False, subscriptions with errors will be reprocessed
                                 passed 24h their last modification (default: False)
        :param bool no_send: if True, no emails are sent. (default: True)
        """
        start = time.time()
        now = fields.Datetime.now()
        yesterday = fields.Datetime.subtract(now, days=1)
        to_be_renewed = self.get_subscriptions_for_ar_filing(
            additional_domain=domain,
            offset=offset,
            limit=limit,
            order=order,
            skip_errors=skip_errors,
            max_next_ar_filing_date=max_next_ar_filing_date,
            min_next_ar_filing_date=min_next_ar_filing_date,
        )
        count = 0
        errors = 0
        for record in to_be_renewed:
            if record.ar_filing_error and record.last_ar_filing_error_date > yesterday:
                _logger.info(
                    f'Skipping [{record.id}] "{record.name}" subscription with error.'
                )
                continue
            try:
                record.create_ar_filing(
                    order_default=order_default, line_default=line_default, send=not no_send
                )
                if commit_on_each_item:
                    self.env.cr.commit()
            except DuplicatedSubscription as e:
                record._log_error("Error creating AR filing quote", e, ar_filing_id=e.duplicated_id, ar_filing_error=True)
                if commit_on_each_item:
                    _logger.exception(e)
                    self.env.cr.rollback()
                else:
                    raise e
                errors += 1
            except Exception as e:
                record._log_error(
                    "Error creating AR filing quote",
                    e,
                    ar_filing_error=True,
                    last_ar_filing_error_date=fields.Datetime.now(),
                )
                if commit_on_each_item:
                    _logger.exception(e)
                    self.env.cr.rollback()
                else:
                    raise e
                errors += 1
            count += 1
            if time_limit and (time.time() - start) > time_limit:
                _logger.info(
                    f"create_ar_filing_quotes_schedule_action truncated, {count} quotes where processed, {errors} errors."
                )
                # trigger the same scheduled action to continue processing subscriptions
                self.env.ref(
                    "cgs_renewal.cgs_renewal_create_ar_filing_quotes_schedule_action"
                )._trigger()
                return

        # Check what to do after finishing iterating.
        if to_be_renewed:
            _logger.info(
                f"create_ar_filing_quotes_schedule_action ends successfully, {count} quotes where processed, {errors} errors."
            )
        else:
            self.env["ir.config_parameter"].set_param(
                LAST_FILING_MONTH_CONFIG_PARAM, date_to_yyyymm(now)
            )
            _logger.info(
                f"create_ar_filing_quotes_schedule_action no renewals to create."
            )

    def compute_ar_filing_date_schedule_action(
        self,
        domain=None,
        offset=0,
        limit=None,
        order="account_id,entity_id",
        commit_on_each_item=True,
        time_limit=THIRTEEN_MINUTES,
    ):
        """Compute ar filing date. Method to be executed from schedule action.

        Params from `model.search` method.
        :param domain: :ref:`A search domain <reference/orm/domains>`
                            to add to search for subscriptions for renewal.
        :param int offset: number of results to ignore (default: none)
        :param int limit: maximum number of records to return (default: all)
        :param str order: sort string (default: account_id, entity_id)
        :param bool commit_on_each_item: if True, commit on each
                                               new date calculation (default: True)
        :param int time_limit: lime limit in seconds, if the time limit is reached,
                               processing is gracefully stopped. (default 13 minutes)
        """
        start = time.time()
        # Allow compute the AR Filing date to specified subscriptions.
        to_be_renewed = self or self.get_subscriptions_need_ar_filing_date(
            additional_domain=domain, offset=offset, limit=limit, order=order
        )
        count = 0
        for record in to_be_renewed:
            try:
                record.compute_ar_filing_date()
                if commit_on_each_item:
                    self.env.cr.commit()
            except Exception as e:
                if commit_on_each_item:
                    _logger.exception(e)
                    self.env.cr.rollback()
                else:
                    raise e
            count += 1
            if time_limit and (time.time() - start) > time_limit:
                _logger.info(
                    f"compute_ar_filing_date_schedule_action truncated, {count} ar filing dates where calculated."
                )
                self.env.ref(
                    "cgs_renewal.cgs_renewal_compute_ar_filing_date_schedule_action"
                )._trigger()
                return
        _logger.info(
            f"compute_ar_filing_date_schedule_action ends successfully, {count} ar filing dates where calculated."
        )

    def _log_error(self, title, error_message, **update_values):
        """Log error at the renewal workflow"""
        message_post = lambda record: record.order_id.message_post
        return _log_error(self, title, error_message, message_post, **update_values)


class CgsProformaInvoice(models.Model):
    _inherit = "cgs.proforma.invoice"

    def create_renewal_proforma_schedule_action(
        self,
        domain=None,
        limit=None,
        order="partner_invoice_id",
        commit_on_each_item=True,
        time_limit=THIRTEEN_MINUTES,
        default=None,
        send_proformas=True,
        waiting_limit=PROFORMA_CRON_WAITING_LIMIT,
    ):
        """Create renewal quotes. Method to be executed from schedule action.

        Renewals process, step #1

        Params from `model.search` method.
        :param domain: :ref:`A search domain <reference/orm/domains>`
                            to add to search for subscriptions for renewal.
        :param int limit: maximum number of records to return (default: all)
        :param str order: sort string (default: partner_invoice_id)
        :param bool commit_on_each_item: if True, commit on each
                                               new proforma creation (default: True)
        :param int time_limit: lime limit in seconds, if the time limit is reached,
                               processing is gracefully stopped. (default 13 minutes)
        :param dict default: default values for renewal proforma invoices.
        :param bool send_proformas: if True, proforma invoices will be sent
                                    to the customer. (default: True)
        :param int waiting_limit: how many days to wait on errors. (default 15 days)
        """
        start = time.time()
        now = fields.Datetime.now()
        # *****CONDITIONS FOR THE EXECUTION*****
        # 1. If the current month renewal quotes creation ends.
        # 2. Or the waiting limit is reached.
        #    This only should happen if there is any persistent error
        #    in the quote creation action.
        get_param = self.env["ir.config_parameter"].sudo().get_param
        last_completed_month = min(
            get_param(LAST_RENEWAL_MONTH_CONFIG_PARAM, ""),
            get_param(LAST_FILING_MONTH_CONFIG_PARAM, ""),
        )
        if last_completed_month != date_to_yyyymm(now):
            if now.day > waiting_limit:
                _logger.warning(
                    f"create_renewal_proforma_schedule_action waiting limit reached, renewals quotes creation not ended."
                )
            else:
                _logger.info(
                    f"create_renewal_proforma_schedule_action skipping execution, renewals quotes creation not ended."
                )
                # trigger the same scheduled action to retry in 24 hours.
                self.env.ref(
                    "cgs_renewal.cgs_renewal_create_renewal_proforma_schedule_action"
                )._trigger(fields.Datetime.add(now, days=1))
                return

        # *****EXECUTION*****
        # 1. Get the renewal quotes for proforma invoice.
        # 2. Group the quotes by invoice contact and renewal group.
        # 3. Create a proforma invoice for each group.
        quotes_for_proforma = self.env["sale.order"].get_renewals_quotes_for_proforma(
            additional_domain=domain, order=order
        )
        count = 0
        errors = 0
        for (partner_id, is_ar), quotes_list in tools.groupby(
            quotes_for_proforma,
            key=lambda quote: (
                quote.partner_invoice_id,
                bool(quote.order_line._is_ar()),
            ),
        ):
            try:
                self.create_renewal_proforma(
                    self.env["sale.order"].browse([q.id for q in quotes_list]),
                    partner_id,
                    default=default,
                    send=send_proformas,
                )
                if commit_on_each_item:
                    self.env.cr.commit()
            except Exception as e:
                if commit_on_each_item:
                    _logger.exception(e)
                    self.env.cr.rollback()
                else:
                    raise e
                errors += 1
            count += 1
            if limit and count >= limit:
                break
            if time_limit and (time.time() - start) > time_limit:
                _logger.info(
                    f"create_renewal_proforma_schedule_action truncated, {count} proforma where processed, {errors} errors."
                )
                # trigger the same scheduled action to continue processing subscriptions
                self.env.ref(
                    "cgs_renewal.cgs_renewal_create_renewal_proforma_schedule_action"
                )._trigger()
                return
        _logger.info(
            f"create_renewal_proforma_schedule_action ends successfully, {count} proforma where processed, {errors} errors."
        )

    def auto_convert_renewal_proforma_schedule_action(
        self,
        domain=None,
        limit=None,
        order="account_id",
        commit_after_each_renewal=True,
        time_limit=THIRTEEN_MINUTES,
        no_invoice=False,
        no_send=False,
    ):
        """Convert renewal proforma invoice. Method to be executed from schedule action.

        Renewals process, step #3

        Params from `model.search` method.
        :param domain: :ref:`A search domain <reference/orm/domains>`
                            to add to search for renewal proforma invoice.
        :param int limit: maximum number of records to return (default: all)
        :param str order: sort string (default: partner_invoice_id)
        :param bool commit_after_each_renewal: if True, commit on each
                                               new proforma convertion (default: True)
        :param int time_limit: lime limit in seconds, if the time limit is reached,
                               processing is gracefully stopped. (default 13 minutes)
        :param bool no_invoice: if True, no invoices are created. (default: False)
        :param bool no_send: if True, no emails are sent. (default: False)
        """
        start = time.time()

        to_convert = self.get_renewals_proforma_for_auto_convert(
            additional_domain=domain, limit=limit, order=order
        )
        count = 0
        progress = 0
        errors = 0
        for proforma in to_convert:
            order_errors = False
            for order in proforma.order_ids.filtered_domain([("state", "in", ("draft", "sent"))]):
                try:
                    # The proforma handles the invoice and communication.
                    order._auto_convert_renewal_quote(True, True)
                    if commit_after_each_renewal:
                        self.env.cr.commit()
                    progress += 1
                except Exception as e:
                    order._log_error("Error On Auto Convert:", e)
                    if commit_after_each_renewal:
                        _logger.exception(e)
                        self.env.cr.rollback()
                        order_errors = True
                    else:
                        raise e
                    errors += 1
                if self._check_convertion_time(start, time_limit, count, progress, errors):
                    return
            # Do not close a proforma with not converted quotes.
            if order_errors:
                continue
            try:
                proforma._auto_convert_renewal_proforma(no_invoice, no_send)
                if commit_after_each_renewal:
                    self.env.cr.commit()
                progress += 1
            except Exception as e:
                proforma._log_error("Error On Auto Convert:", e)
                if commit_after_each_renewal:
                    _logger.exception(e)
                    self.env.cr.rollback()
                else:
                    raise e
                errors += 1
            count += 1
            if limit and count >= limit:
                break
            if self._check_convertion_time(start, time_limit, count, progress, errors):
                return
        _logger.info(
            f"auto_convert_renewal_proforma_schedule_action ends successfully, {count} proforma where processed, {errors} errors."
        )

    def _check_convertion_time(self, start, time_limit, count, progress, errors):
        if time_limit and (time.time() - start) > time_limit:
            # Prevent infinite recursion.
            if not progress:
                _logger.info(f"auto_convert_renewal_proforma_schedule_action stopped due to timeout without progress.")
                return True
            _logger.info(f"auto_convert_renewal_proforma_schedule_action truncated, {count} proforma where processed, {errors} errors.")
            self.env.ref("cgs_renewal.cgs_renewal_convert_renewal_proforma_schedule_action")._trigger()
            return True
        return False

    def drip_campaign_renewal_proforma_schedule_action(
        self,
        domain=None,
        limit=None,
        order="account_id",
        commit_after_each_renewal=True,
        time_limit=THIRTEEN_MINUTES,
        date_to_process=None,
    ):
        """Send email renewal proforma invoice. Method to be executed from schedule action.

        Handles the renewal proforma drip campaign scheduling action by sending emails for proformas
        matching specified criteria. Processes records iteratively and supports options for committing
        after each renewal, a time limit for operation, and filtering based on provided domain.

        Renewals process

        Params from `model.search` method.
        :param domain: :ref:`A search domain <reference/orm/domains>`
                            to add to search for renewal proforma invoice.
        :param int limit: maximum number of records to return (default: all)
        :param str order: sort string (default: account_id)
        :param bool commit_after_each_renewal: if True, commit on each
                                               email is sent (default: True)
        :param int time_limit: lime limit in seconds, if the time limit is reached,
                               processing is gracefully stopped. (default 13 minutes)
        :param date date_to_process: date to process. (default: today)
        """
        start = time.time()

        to_send = self.get_record_to_send_email(
            additional_domain=domain, limit=limit, order=order, date_to_process=date_to_process
        )
        count = 0
        errors = 0
        for proforma in to_send:
            try:
                proforma.action_send_mail(after_of=date_to_process)
                if commit_after_each_renewal:
                    self.env.cr.commit()
            except Exception as e:
                proforma._log_error("Error On Drip Campaign:", e)
                if commit_after_each_renewal:
                    _logger.exception(e)
                    self.env.cr.rollback()
                else:
                    raise e
                errors += 1
            count += 1
            if limit and count >= limit:
                break
            if time_limit and (time.time() - start) > time_limit:
                _logger.info(
                    f"drip_campaign_renewal_proforma_schedule_action truncated, {count} proforma where processed, {errors} errors."
                )
                self.env.ref(
                    "cgs_renewal.cgs_renewal_drip_campaign_renewal_proforma_schedule_action"
                )._trigger()
                return
        _logger.info(
            f"drip_campaign_renewal_proforma_schedule_action ends successfully, {count} proforma where processed, {errors} errors."
        )

    def _log_error(self, title, error_message, **update_values):
        """Log error at the renewal workflow"""
        message_post = lambda record: record.message_post
        return _log_error(self, title, error_message, message_post, **update_values)


class SaleOrder(models.Model):
    _inherit = "sale.order"

    def auto_convert_renewal_quotes_schedule_action(
        self,
        domain=None,
        limit=None,
        order="ordered_for_id",
        commit_after_each_renewal=True,
        time_limit=THIRTEEN_MINUTES,
        no_invoice=False,
        no_send=False,
    ):
        """Convert renewal quotes. Method to be executed from schedule action.

        Renewals process, step #3

        Params from `model.search` method.
        :param domain: :ref:`A search domain <reference/orm/domains>`
                            to add to search for renewal quotes.
        :param int limit: maximum number of records to return (default: all)
        :param str order: sort string (default: partner_invoice_id)
        :param bool commit_after_each_renewal: if True, commit on each
                                               new proforma creation (default: True)
        :param int time_limit: lime limit in seconds, if the time limit is reached,
                               processing is gracefully stopped. (default 13 minutes)
        :param bool no_invoice: if True, no invoices are created. (default: False)
        :param bool no_send: if True, no emails are sent. (default: False)
        """
        start = time.time()

        to_convert = self.get_renewals_quotes_for_auto_convert(
            additional_domain=domain, limit=limit, order=order
        )
        count = 0
        errors = 0
        for quote in to_convert:
            try:
                quote._auto_convert_renewal_quote(no_invoice, no_send)
                if commit_after_each_renewal:
                    self.env.cr.commit()
            except Exception as e:
                quote._log_error("Error On Auto Convert:", e)
                if commit_after_each_renewal:
                    _logger.exception(e)
                    self.env.cr.rollback()
                else:
                    raise e
                errors += 1
            count += 1
            if limit and count >= limit:
                break
            if time_limit and (time.time() - start) > time_limit:
                _logger.info(
                    f"auto_convert_renewal_quotes_schedule_action truncated, {count} quotes where processed, {errors} errors."
                )
                self.env.ref(
                    "cgs_renewal.cgs_renewal_convert_renewal_quotes_schedule_action"
                )._trigger()
                return
        _logger.info(
            f"auto_convert_renewal_quotes_schedule_action ends successfully, {count} quotes where processed, {errors} errors."
        )

    def drip_campaign_renewal_quote_schedule_action(
        self,
        domain=None,
        limit=None,
        order="ordered_for_id",
        commit_after_each_renewal=True,
        time_limit=THIRTEEN_MINUTES,
        date_to_process=None,
    ):
        """Send email renewal quote. Method to be executed from schedule action.

        Handles the renewal quotes drip campaign scheduling action by sending emails for quotes
        matching specified criteria. Processes records iteratively and supports options for committing
        after each renewal, a time limit for operation, and filtering based on provided domain.

        Renewals process

        Params from `model.search` method.
        :param domain: :ref:`A search domain <reference/orm/domains>`
                            to add to search for renewal quotes.
        :param int limit: maximum number of records to return (default: all)
        :param str order: sort string (default: account_id)
        :param bool commit_after_each_renewal: if True, commit on each
                                               email is sent (default: True)
        :param int time_limit: lime limit in seconds, if the time limit is reached,
                               processing is gracefully stopped. (default 13 minutes)
        :param date date_to_process: date to process. (default: today)
        """
        start = time.time()

        to_send = self.get_record_to_send_email(
            additional_domain=domain, limit=limit, order=order, date_to_process=date_to_process
        )
        count = 0
        errors = 0
        for proforma in to_send:
            try:
                proforma.action_send_mail(after_of=date_to_process)
                if commit_after_each_renewal:
                    self.env.cr.commit()
            except Exception as e:
                proforma._log_error("Error On Drip Campaign:", e)
                if commit_after_each_renewal:
                    _logger.exception(e)
                    self.env.cr.rollback()
                else:
                    raise e
                errors += 1
            count += 1
            if limit and count >= limit:
                break
            if time_limit and (time.time() - start) > time_limit:
                _logger.info(
                    f"drip_campaign_renewal_quote_schedule_action truncated, {count} quotes where processed, {errors} errors."
                )
                self.env.ref(
                    "cgs_renewal.cgs_renewal_drip_campaign_renewal_quote_schedule_action"
                )._trigger()
                return
        _logger.info(
            f"drip_campaign_renewal_quote_schedule_action ends successfully, {count} quotes where processed, {errors} errors."
        )

    def billing_in_arrears_schedule_action(
        self,
        domain=None,
        limit=None,
        order="partner_invoice_id,auto_convert,auto_created",
        commit_on_each_item=True,
        # TODO: Creating invoices can take several minutes, maybe we should keep a lower limit.
        time_limit=THIRTEEN_MINUTES,
        max_completion_date=None,
        min_completion_date=None,
        no_send=True,
    ):
        """Create Billing in Arrears Invoices. Method to be executed from schedule action.

        Params from `model.search` method.
        :param domain: :ref:`A search domain <reference/orm/domains>`
                            to add to search for orders to invoice.
        :param int limit: maximum number of records to return (default: all)
        :param str order: sort string (default: partner_invoice_id,auto_convert,auto_created)
        :param bool commit_on_each_item: if True, commit on each
                                         new invoice creation (default: True)
        :param int time_limit: lime limit in seconds, if the time limit is reached,
                               processing is gracefully stopped. (default 13 minutes)
        :param date max_completion_date: maximal completion date to pick up.
                                         (Default first day of the current month)
        :param date min_completion_date: minimal completion date to pick up.
                                         (Default 2 months prior max_completion_date)
        :param bool no_send: if False, invoices will be sent
                             to the customer. (default: True)
        """
        start = time.time()
        orders_to_invoice = self.get_orders_to_billing_in_arrears(
            additional_domain=domain,
            order=order,
            max_completion_date=max_completion_date,
            min_completion_date=min_completion_date,
        )
        count = 0
        errors = 0
        for _, orders_list in tools.groupby(
            orders_to_invoice,
            key=lambda order: (
                order.partner_invoice_id,
                # Is renewal or AR Filing
                order.auto_convert or order.auto_created,
                # Is other renewals.
                order.auto_convert and not bool(order.order_line._is_ar()),
            ),
        ):
            orders = self.browse([q.id for q in orders_list])
            try:
                # TODO: Set a limit for how many orders can be included in the same invoice.
                #  Set a correspondence between the number of order lines to be invoiced
                #  and the remining time.
                invoices = orders._create_invoices()
                if not no_send:
                    invoices.send_invoice_mail()
                if commit_on_each_item:
                    self.env.cr.commit()
                count += len(invoices)
            except Exception as e:
                orders._log_error(
                    "Error On Create In Arrears Invoices:",
                    e,
                    billing_in_arrears_error=True,
                    billing_in_arrears_error_date=fields.Datetime.now(),
                )
                if commit_on_each_item:
                    _logger.exception(e)
                    self.env.cr.rollback()
                else:
                    raise e
                errors += 1
            if limit and count >= limit:
                break
            if time_limit and (time.time() - start) > time_limit:
                _logger.info(
                    f"billing_in_arrears_schedule_action truncated, {count} new invoices where created, {errors} errors."
                )
                # trigger the same scheduled action to continue processing subscriptions
                self.env.ref(
                    "cgs_renewal.cgs_renewal_billing_in_arrears_schedule_action"
                )._trigger()
                return
        _logger.info(
            f"billing_in_arrears_schedule_action ends successfully, {count} new invoices where created, {errors} errors."
        )

    def _log_error(self, title, error_message, **update_values):
        """Log error at the renewal workflow"""
        message_post = lambda record: record.message_post
        return _log_error(self, title, error_message, message_post, **update_values)
