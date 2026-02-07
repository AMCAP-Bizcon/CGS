import base64
import csv
import logging
import os

from pathlib import Path

from odoo import fields, models
from odoo.addons.cgs.const import PRODUCT_NAME_RA_PAST_DUE, PRODUCT_NAME_AR_ONE_TIME, FILING_SPEED_ATTR_NAME, \
    FILING_SPEED_ROUTINE
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)


class CgsFulfillmentStatus(models.TransientModel):
    _name = 'cgs.renewal.update'
    _description = 'Update Renewal Quotes'

    file_upload = fields.Binary(string='CSV to Process')

    def action_update_renewals(self):
        home = Path.home()
        _logger.info(home)
        _logger.info(os.listdir(home))
        config = self.env['ir.config_parameter'].sudo()
        sub_dir = config.get_param('cgs.de_notice_sub_dirs')
        de_notice_dir = f'{home}/{sub_dir}/'
        _logger.info(de_notice_dir)

        file = base64.b64decode(self.file_upload)
        file_string = file.decode('utf-8')
        lines = file_string.splitlines()
        ar_filing_speed_ptav = self.env['product.template.attribute.value'].search(
            [('product_tmpl_id.name', '=', PRODUCT_NAME_AR_ONE_TIME),
             ('attribute_id.name', '=', FILING_SPEED_ATTR_NAME),
             ('name', '=', FILING_SPEED_ROUTINE)])

        de_past_due_tag = self._get_past_due_tag()

        if len(lines) > 1:
            lines.pop(0)
            for row in csv.reader(lines, quotechar='"', delimiter=',',
                                 quoting=csv.QUOTE_ALL):
                try:
                    if len(row) > 1:
                        file_number = row[3].strip()
                        unit = self.env['cgs.entity.unit'].search([('state_file_number', '=', file_number)])
                        if unit:
                            unit.ensure_one()
                            if unit.jurisdiction_id.code != 'DE':
                                raise ValidationError(
                                    f'Entity Unit with file number {file_number} is not in DE jurisdiction.  '
                                    f'Please remove this file number or update the jurisdiction in the unit detail screen')

                            entity = unit.entity_id
                            quote = self._get_quote_to_update(entity)
                            if quote:
                                self._update_quote(quote, row, entity, unit, ar_filing_speed_ptav, de_past_due_tag,
                                                   de_notice_dir)
                            else:
                                details = f'Unable to find quote for file number {file_number}'
                                self.env['cgs.automation.result']._save_result('Renewal Update Process', entity,
                                                                               'Warning', details)
                        else:
                            details = f'Unable to find unit with file number {file_number}'
                            self.env['cgs.automation.result']._save_result('Renewal Update Process', None,
                                                                           'Warning', details)

                    else:
                        details = f'Unable to process row: {row}'
                        self.env['cgs.automation.result']._save_result('Renewal Update Process', None,
                                                                       'Error', details)
                except Exception as e:
                    details = f'Unable to process row: {row}'
                    self.env['cgs.automation.result']._save_result('Renewal Update Process', None,
                                                                   'Error', details)
                    _logger.error(details, e)

        return {'type': 'ir.actions.act_window_close'}

    def _update_quote(self, quote, row, entity, unit, ar_filing_speed_ptav, de_past_due_tag, de_notice_dir):

        amount_due = float(row[4].strip())
        amount_past_due = float(row[5].strip())
        delinquent_ra_years = int(row[6].strip())
        notice_filename = row[7].strip()

        if notice_filename:
            self._upsert_notice(quote, unit, notice_filename, de_notice_dir)
            details = f'Updated quote {quote.name} for entity {entity.name} to include notice {notice_filename}'
            self.env['cgs.automation.result']._save_result('Renewal Update Process', entity, 'Success', details, [unit],
                                                           quote)

        if amount_due > 1000:
            # if amount due is over 1000, the customer must self file AR, so remove these lines from quote
            self._remove_ar_lines(quote)
            details = f'Updated quote {quote.name} for entity {entity.name} to remove AR line item amount due: {amount_due}'
            self.env['cgs.automation.result']._save_result('Renewal Update Process', entity, 'Success', details, [unit],
                                                           quote)

        if amount_past_due > 0:
            if de_past_due_tag not in quote.tag_ids:
                quote.write({'tag_ids': [(4, de_past_due_tag.id)]})
                details = f'Updated quote {quote.name} for entity {entity.name} to include past due tag.  Amount due {amount_due}'
                self.env['cgs.automation.result']._save_result('Renewal Update Process', entity, 'Success', details,
                                                               [unit], quote)

        # It was determined after the below code was developed that past due line items/payments should not be
        # handled in Galaxy due to accounting requirements.  Leaving this code here as it was tested locally and
        # may be useful next year
        # elif amount_due > current_year_due:
        #     # if the customer owes the state more then the default amount, then add an optional line item for the
        #     # past due AR filing
        #     self._add_past_ar(quote, entity, unit, amount_due, current_year_due, ar_filing_speed_ptav)

        # if delinquent_ra_years > 0:
        #     self._add_past_ra(quote, entity, unit, delinquent_ra_years)

    def _get_past_due_tag(self):
        tag = self.env['crm.tag'].search([('name', '=', 'DE AR 2023 Past Due')])
        if not tag:
            tag = self.env['crm.tag'].create({'name': 'DE AR 2023 Past Due'})
        return tag

    def _upsert_notice(self, quote, unit, notice_filename, de_notice_dir):
        notice = quote.notice_id
        if notice:
            notice.unlink()

        notice = self.env['cgs.entity.notice'].create({'entity_unit_id': unit.id, 'name': notice_filename})
        data = self._get_notice_data(de_notice_dir + notice_filename)
        attachment = self.env['ir.attachment'].create({
            'name': notice_filename,
            'res_id': notice.id,
            'res_model': 'cgs.entity.notice',
            'datas': data,
            'type': 'binary',
            'mimetype': 'application/pdf',
        })
        notice.update({'attachment_id': attachment.id})
        quote.update({'notice_id': notice.id})

    def _get_notice_data(self, notice_path):
        file = open(notice_path, 'rb')
        out = file.read()
        file.close()
        return base64.b64encode(out)

    def _add_past_ar(self, quote, entity, unit, amount_due, current_year_due, ar_filing_speed_ptav):
        self._remove_ar_lines(quote)
        product = quote._get_product(PRODUCT_NAME_AR_ONE_TIME, entity, jurisdiction=None,
                                     filing_speed_name=FILING_SPEED_ROUTINE,
                                     jurisdiction_name=unit.jurisdiction_id.name)

        line = quote._create_order_line(PRODUCT_NAME_AR_ONE_TIME, product=product, optional=True)

        fee = line.price_unit - current_year_due
        # At this point in time, optional order line items do not specify a cost and fee so calculate total price
        line.price_unit = fee + (amount_due - current_year_due)
        _logger.info(f'Updated quote {quote.name} to include optional past due AR price: {line.price_unit}')

    def _add_past_ra(self, quote, entity, unit, quantity):
        self._remove_ra_lines(quote)
        product = quote._get_product(PRODUCT_NAME_RA_PAST_DUE, entity, jurisdiction=None,
                                     jurisdiction_name=unit.jurisdiction_id.name)

        quote._create_order_line(PRODUCT_NAME_RA_PAST_DUE, product=product, quantity=quantity)
        _logger.info(f'Updated quote {quote.name} to include past due RA for {quantity} years')

    def _remove_ar_lines(self, quote):
        for line in quote.order_line:
            if line.product_template_id._is_ar():
                line.unlink()
        for line in quote.sale_order_option_ids:
            if line.product_id.product_tmpl_id._is_ar():
                line.unlink()

    def _remove_ra_lines(self, quote):
        for line in quote.order_line:
            if line.product_template_id.name == PRODUCT_NAME_RA_PAST_DUE:
                line.unlink()

    def _get_quote_to_update(self, entity):
        '''

        :param entity:
        :return: The quote that should be updated with values from report.  It is assumed a renewal quote that not
                    expired and contains a DE RA line is the one to be updated.
        '''
        renewal_quotes = self.env['sale.order'].search(
            [('entity_id', '=', entity.id), ('state', 'in', ['draft', 'sent']),
             ('auto_convert', '=', True)])
        if renewal_quotes:
            for quote in renewal_quotes:
                if not quote.is_expired:
                    for line in quote.order_line:
                        if line.product_template_id._is_ra() and line.jurisdiction_id.name.lower() == 'delaware':
                            return quote
        return None
