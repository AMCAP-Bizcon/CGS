import logging
from datetime import date
from odoo import api, models, fields, registry
from odoo.addons.cgs_entity.renewal_helper import generate_order_line_query

_logger = logging.getLogger(__name__)


class CgsInvoiceReminder(models.Model):
    _name = 'cgs.invoice.reminder'
    _description = 'CGS Invoice Reminder'

    order_id = fields.Many2one('sale.order', required=True)

    interval = fields.Char(required=True)

    @api.model
    def _send_invoice_reminders_for_all(self, campaign, batch_size=None):
        campaign.sort(reverse=True)
        config = self.env['ir.config_parameter'].sudo()
        company_ids_to_process = [i for i in
                                  map(int, config.get_param('cgs.scheduled_renewal_company_ids_for_all').split(','))]
        domain = generate_order_line_query(env=self.env, company_ids=company_ids_to_process, order_state=['sale'],
                                           check_invoice=True)
        sale_order_lines = self.env['sale.order.line'].search(domain)
        account_dictionary = {}
        count = 0
        cr = registry(self._cr.dbname).cursor()
        try:
            for renewal_order_line in sale_order_lines:
                if not renewal_order_line.order_id.primary_contact_id or not renewal_order_line.order_id.primary_contact_id.email:
                    _logger.warning(
                        f'Unable to email reminder for invoice: {renewal_order_line.order_id.name}, Either no contact available or contact does not have email defined.')
                    continue
                if batch_size and count >= batch_size:
                    break
                renewal_settings = renewal_order_line.order_id.ordered_for_id.get_account_renewal_settings(
                    account_dictionary=account_dictionary)
                if renewal_settings['billing_method'] != 'CC':
                    continue
                last_email_sent = renewal_order_line.order_id._get_last_renewal_reminder_sent('invoice')
                today = date.today()
                renewal_date = renewal_order_line.order_id.date_order.date()
                invoice_total_days_past = (today - renewal_date).days

                next_email_index = None
                for i, days in enumerate(campaign):
                    if invoice_total_days_past >= days:
                        next_email_index = i
                        break

                if next_email_index is None:
                    continue

                last_email_sent_date = last_email_sent and last_email_sent.create_date.date()
                last_email_stage = last_email_sent and (last_email_sent_date - renewal_date).days

                send_mail = False
                if not last_email_sent or last_email_stage < campaign[next_email_index]:
                    send_mail = True

                if not send_mail and next_email_index == 0:
                    if today.month == 1 and today.day == 1:
                        send_mail = True

                if send_mail:
                    interval = next_email_index is not None and campaign[next_email_index]
                    for invoice in renewal_order_line.order_id.invoice_ids:
                        if invoice.state == "posted" and invoice.payment_state != "paid":
                            invoice.send_invoice_mail(is_reminder=True, is_renewal_cron=True)
                            self.create({
                                'order_id': renewal_order_line.order_id.id,
                                'interval': interval is not None or '1st Jan',
                            })
                            cr.commit()
                            _logger.info(
                                f'Reminder email for order {renewal_order_line.order_id.name} invoice {invoice.name} has been sent successfully')
                            count += 1
        except Exception as e:
            cr.rollback()
            _logger.info(f'exception sending subscription renewal invoice reminders - {e}')
        finally:
            cr.close()
