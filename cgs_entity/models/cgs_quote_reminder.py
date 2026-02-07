from datetime import timedelta, date
from dateutil.relativedelta import relativedelta
import logging
from odoo import api, models, fields, registry
from odoo.addons.cgs_entity.renewal_helper import generate_order_line_query

_logger = logging.getLogger(__name__)


class CgsQuoteReminder(models.Model):
    _name = 'cgs.quote.reminder'
    _description = 'CGS Quote Reminder'

    order_id = fields.Many2one('sale.order', required=True)

    interval = fields.Integer(required=True)

    @api.model
    def _send_quote_reminders(self, intervals, renewal_only=True, batch_size=None):
        '''
        Scheduled process to send reminder emails for quotes
        :param intervals: list of intervals in days to send reminders
        :param renewal_only: Defaults to true, will only send reminders of renewal quotes
        :param batch_size: If specified will limit the number of reminder emails send in one execution of this process
        :return:
        '''
        config = self.env['ir.config_parameter'].sudo()
        company_ids_to_process = [i for i in map(int, config.get_param('cgs.scheduled_renewal_company_ids').split(','))]
        domain = [('company_id', 'in', company_ids_to_process), ('state', '=', 'sent'),
                  ('is_expired_searchable', '=', False)]

        if renewal_only:
            domain += [('auto_convert', '=', True)]

        quotes = self.env['sale.order'].search(domain)
        today = fields.Date.today()
        interval_count = len(intervals)
        count = 0

        for quote in quotes:
            if quote.partner_id.email:
                if not batch_size or count < batch_size:
                    sent_reminders = quote.reminder_ids

                    sent_count = len(sent_reminders)

                    if sent_count < interval_count:
                        interval = intervals[sent_count]

                        if not quote.reminder_ids.filtered(lambda r: r.interval == interval):
                            date_to_compare = quote.validity_date - timedelta(days=interval)
                            if date_to_compare <= today:
                                self._send_reminder(quote)
                                self.create({
                                    'order_id': quote.id,
                                    'interval': interval,
                                })
                                _logger.info(f'Sent {interval} day reminder for quote {quote.name}')
                                count += 1
                        else:
                            _logger.debug(
                                f'{sent_count} reminder emails already sent for quote {quote.name} will not send again')
                    else:
                        _logger.debug(
                            f'{sent_count} reminder emails already sent for quote {quote.name} will not send again')
            else:
                _logger.warning(
                    f'Unable to email reminder for quote: {quote.name}  Contact: {quote.partner_id.name} does not have email defined.')

    @api.model
    def _send_quote_reminders_for_all(self, campaign, batch_size=None):
        campaign.sort(reverse=True)
        config = self.env['ir.config_parameter'].sudo()
        company_ids_to_process = [i for i in
                                  map(int, config.get_param('cgs.scheduled_renewal_company_ids_for_all').split(','))]
        # Get the first and last date of next month
        first_date_next_month = date.today() + relativedelta(months=1, day=1)
        last_date_next_month = date.today() + relativedelta(months=2, day=1, days=-1)
        # get last date of current month
        last_date_current_month = date.today() + relativedelta(months=1, day=1, days=-1)

        domain = generate_order_line_query(env=self.env,company_ids=company_ids_to_process, order_state=['sent'],
                                           date_start=first_date_next_month, date_end=last_date_next_month,
                                           include_is_expired_searchable=True)
        sale_order_lines = self.env['sale.order.line'].search(domain)

        account_dictionary = {}
        count = 0
        cr = registry(self._cr.dbname).cursor()
        try:
            for quote in sale_order_lines:
                if not quote.order_id.primary_contact_id or not quote.order_id.primary_contact_id.email:
                    _logger.warning(
                        f'Unable to email reminder for quote: {quote.order_id.name}, Either no contact available or contact does not have email defined.')
                    continue

                if batch_size and count >= batch_size:
                    break
                renewal_settings = quote.order_id.ordered_for_id.get_account_renewal_settings(
                    account_dictionary=account_dictionary)
                if renewal_settings['billing_method'] != 'CC':
                    continue
                last_email_sent = quote.order_id._get_last_renewal_reminder_sent('quote')
                quote_total_remaining_days = (last_date_current_month - date.today()).days
                last_email_sent_date = last_email_sent and last_email_sent.create_date.date()
                for i, interval in enumerate(campaign):
                    if quote_total_remaining_days > interval:
                        continue
                    if last_email_sent and (last_date_current_month - last_email_sent_date).days <= interval:
                        continue
                    quote.order_id.send_quotation_mail(is_reminder=True, is_renewal_cron=True)
                    self.create({
                        'order_id': quote.order_id.id,
                        'interval': interval,
                    })
                    cr.commit()
                    _logger.info(f'Sent {interval} day reminder for quote {quote.order_id.name}')
                    count += 1
                    break
        except Exception as e:
            cr.rollback()
            _logger.info(f'exception sending subscription renewal quote reminders - {e}')
        finally:
            cr.close()

    def _send_reminder(self, quote):
        template_id = quote._find_mail_template()
        subject = f'REMINDER TIME SENSITIVE: {quote.company_id.name} - Registered Agent & Annual Report Renewal Quotation'
        quote.with_context(is_reminder=True).message_post_with_template(template_id, composition_mode='comment',
                                                                        email_layout_xmlid="mail.mail_notification_paynow")
