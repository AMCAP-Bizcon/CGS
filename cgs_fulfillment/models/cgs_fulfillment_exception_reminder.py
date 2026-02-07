from datetime import datetime, timedelta
import holidays
import logging
from odoo import api, models, fields, tools, registry
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)


class CgsFulfillmentExceptionReminder(models.Model):
    _name = 'cgs.fulfillment.exception.reminder'
    _description = 'CGS Fulfillment Exception Reminder'

    fulfillment_exception_rel_id = fields.Many2one('cgs.sale.order.fulfillment.exception.rel', required=True)
    interval = fields.Integer(required=True)
    message_id = fields.Many2one('mail.message', string='Message')
    reminder_date = fields.Datetime(string='Exception Reminder Date')

    @api.model
    def _send_exception_reminders(self, intervals, batch_size=None, starting_exception_date=None):
        '''
        Scheduled process to send reminder emails for fulfillment exceptions
        :param intervals: list of intervals in business days to send reminders
        :param batch_size: If specified, will limit the number of reminder emails sent in one execution of this process
        :param starting_exception_date: If specified, will only send reminders for exceptions created on or after date
        :return:
        '''
        config = self.env['ir.config_parameter'].sudo()
        company_ids_to_process = [i for i in
                                  map(int, config.get_param('cgs.exception_reminder_company_ids').split(','))]
        domain = [('order_id.company_id', 'in', company_ids_to_process),
                  ('is_resolved', '=', False),
                  ('exception_type', '!=', 'exception_internal')]

        if starting_exception_date:
            domain.append(('exception_date', '>=', starting_exception_date))

        exceptions = self.env['cgs.sale.order.fulfillment.exception.rel'].search(domain)
        today = fields.Date.today()
        interval_count = len(intervals)
        count = 0

        # Use a dedicated cursor to allow commit per email inside the loop. This helps avoid rollbacks, reprocessing
        # and potential duplicate emails when there's an exception when processing a large batch.
        cr = registry(self._cr.dbname).cursor()
        try:
            for exception in exceptions:
                if not batch_size or count < batch_size:
                    sent_reminders = exception.reminder_ids
                    # if final reminder has been sent, do not send any more reminders
                    if not sent_reminders.filtered(lambda r: r.interval == intervals[-1:][0]):
                        business_days_since_exception = self._calculate_business_days(exception.exception_date.date(),
                                                                                      today)
                        # calculate current interval based on days since exception instead of how many already sent
                        # avoids potential for multiple intervals sent too close together following an extended outage
                        interval = self._calculate_current_interval(intervals, business_days_since_exception)
                        # send if today is in an interval and that interval has not been sent
                        if interval and not sent_reminders.filtered(lambda r: r.interval == interval):
                            # send if not waiting for reply to last email
                            if self._waiting_for_reply(exception):
                                if exception.order_id.state not in ['cancel', 'done'] \
                                        and exception.workflow_id.status == 'waiting_for_client':
                                    is_final = (interval == intervals[-1:][0])
                                    reminder_message_id = self._send_reminder(exception, is_final)
                                    self.create({
                                        'fulfillment_exception_rel_id': exception.id,
                                        'interval': interval,
                                        'message_id': reminder_message_id.id,
                                        'reminder_date': fields.Datetime.now(),
                                    })
                                    cr.commit()
                                    _logger.info(
                                        f'sent {interval} day reminder for exception {exception.name} on order {exception.order_id.name}')
                                    count += 1
                                else:
                                    _logger.debug(
                                        f'reminder email not sent for exception {exception.name} on order {exception.order_id.name} because of order state or fulfillment status. Order State: {exception.order_id.state} Fulfillment Status: {exception.workflow_id._get_subtask().status}')
                            else:
                                _logger.debug(
                                    f'reply received for most recent email to customer for exception {exception.name} on order {exception.order_id.name}, no need to send reminder')
                        else:
                            _logger.debug(
                                f'first interval not arrived or reminder email for {interval} day interval already sent for exception {exception.name} on order {exception.order_id.name} will not send again')
                    else:
                        _logger.debug(
                            f'final reminder email already sent for exception {exception.name} on order {exception.order_id.name} will not send again')
        except Exception as e:
            cr.rollback()
            _logger.info(f'exception sending fulfillment exception reminders - {e}')
        finally:
            cr.close()

    def _send_reminder(self, exception, is_final=False):
        template_id = exception.find_reminder_mail_template()
        fulfillment = exception.workflow_id._get_subtask().with_context(fulfillment_exception=exception,
                                                                        is_final_reminder=is_final)
        fulfillment.message_post_with_template(template_id.id, composition_mode='comment',
                                               message_type='comment',
                                               record_name=f'{"FINAL " if is_final else ""}REMINDER: {exception.message_id.record_name}')
        return fulfillment.message_ids.filtered(lambda m: m.message_type == 'comment')[0]

    def _waiting_for_reply(self, exception):
        # waiting for a reply is true if there is no reply email after the date of the last email to the customer
        # using create_date because mail_message.date field seems to have incorrect timezone for incoming emails
        if not exception.message_id:
            _logger.debug(
                f'cgs.sale.order.fulfillment.exception.rel id: {exception.id} does not have a message_id')
            return False
        if len(exception.reminder_ids) == 0:
            # only the exception email has been sent, use it's date
            last_email_date = exception.message_id.create_date
        else:
            # use date of last reminder email sent
            last_email_date = exception.reminder_ids[-1].message_id.create_date

        waiting = True if self.env['mail.message'].sudo().search_count([
                ('model', '=', exception.workflow_id._get_subtask()._name),
                ('res_id', '=', exception.workflow_id._get_subtask().id),
                ('message_type', '=', 'email'),
                ('is_internal', '=', False),
                ('email_from', '!=', exception.message_id.email_from),
                ('create_date', '>', last_email_date),
            ]) == 0 else False
        return waiting

    def _calculate_business_days(self, start_date, end_date):
        # returns number of business days between start_date and end_date that are not weekends or holidays
        us_holidays = holidays.UnitedStates()
        business_days = 0
        start_date += timedelta(days=1)
        while start_date <= end_date:
            if start_date.weekday() < 5 and start_date not in us_holidays:
                business_days += 1
            start_date += timedelta(days=1)
        return business_days

    def _calculate_current_interval(self, intervals, days_since_exception):
        # find the element in the list that's greater than or equal to days_since_exception or the last one
        for idx, interval in enumerate(intervals):
            if days_since_exception >= interval and (idx+1 >= len(intervals) or days_since_exception < intervals[idx+1]):
                return interval
