
from odoo import models, fields, api, exceptions
from odoo.addons.cgs.const import PRODUCT_NAME_AR_OPT_IN, PRODUCT_NAME_AR_FILING_ONE_TIME, PRODUCT_NAME_RA
import xlsxwriter
import base64
import io
from datetime import date, timedelta
from odoo.tools.date_utils import subtract, start_of, end_of, get_month
import logging

_logger = logging.getLogger(__name__)

class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    fulfillment_workflow_id = fields.Many2one('cgs.fulfillment.workflow', string='Workflow', copy=False)
    fulfillment_status = fields.Selection(related='fulfillment_workflow_id.status', copy=False, store=True)
    fulfillment_status_updated_timestamp = fields.Datetime(related='fulfillment_workflow_id.status_updated_timestamp',
                                                           copy=False, store=True)
    is_fulfillment_in_progress = fields.Boolean(compute='_compute_fulfillment_in_progress')

    account_id = fields.Many2one(related='entity_id.account_id', store=True)
    product_template_id = fields.Many2one(related='product_id.product_tmpl_id', store=True)

    external_status = fields.Char(compute='_compute_external_status')

    disbursement_ids = fields.One2many(related='fulfillment_workflow_id.disbursement_ids')

    date_sent_to_cosmos = fields.Date(string='Sent to Cosmos', readonly=True)
    is_cosmos_failed = fields.Boolean(default=False, string="COSMOS Report - failed lines", readonly=True)

    def _compute_external_status(self):
        # Map internal fulfillment status to values more relevant to external customers & partners
        for line in self:
            fulfillment_status = line.fulfillment_status

            if fulfillment_status == 'waiting_for_client':
                line.external_status = 'Waiting for Client'

            elif fulfillment_status == 'cancelled':
                line.external_status = 'Cancelled'

            elif fulfillment_status == 'ready_for_delivery' or fulfillment_status == 'waiting_for_state':
                line.external_status = 'Waiting for State'

            elif fulfillment_status == 'complete':
                line.external_status = 'Complete'

            else:
                line.external_status = 'In Progress'

    def _compute_fulfillment_in_progress(self):
        for line in self:
            if line.fulfillment_workflow_id and line.fulfillment_workflow_id._is_in_progress():
                line.is_fulfillment_in_progress = True
            else:
                line.is_fulfillment_in_progress = False

    def _create_entity_data(self):
        line = self
        order = line.order_id
        if line.product_template_id._is_boat():
            boat = line.boat_id
            if boat:
                boat.status = 'pending'
            else:
                self.env['cgs.boat']._create_from_order(order, line)
        elif line.product_template_id._is_dba():
            dba = line.dba_id
            if dba:
                dba.status = 'pending'
            else:
                self.env['cgs.entity.dba']._create_from_order(order, line)

    def _create_fulfillment(self):
        specified_start_date = self.order_id._get_subscription_start_date_from_order()
        line = self
        # Determine workflow name from entity name
        entity_id = line.entity_id
        name = entity_id.name + " : " + line.product_id.name

        # Determine filing type based on product template/service type
        if line.product_template_id.is_formation():
            filing_type = 'domestic'
        elif line.jurisdiction_id and entity_id.domestic_jurisdiction_id and \
                line.jurisdiction_id.name == entity_id.domestic_jurisdiction_id.name:
            filing_type = 'domestic'
        else:
            filing_type = 'foreign'

        jurisdiction_id = None
        entity_unit_id = None
        entity_unit = None
        if line.jurisdiction_id:

            # Search for jurisdiction based on product attribute
            jurisdiction_id = line._get_juridsiction().id

            # If jurisdiction is a res.country.state attach to a unit, otherwise skip unit level processing
            if jurisdiction_id:
                if line.product_template_id.create_unit:
                # Create entity unit for jurisdiction if it does not already exist
                    entity_unit = self.env['cgs.entity.unit'].search(
                        [('entity_id', '=', entity_id.id), ('jurisdiction_id', '=', jurisdiction_id)])
                    if not entity_unit:
                        entity_unit = entity_id._create_entity_unit(jurisdiction_id, filing_type=filing_type)
                    else:
                        entity_unit.ensure_one()
                    entity_unit_id = entity_unit.id
                # Check if line item is a subscription and set dates
                if line.product_template_id._is_subscription():
                    if specified_start_date:
                        line._set_subscription_dates(specified_start_date.year, specified_start_date.month,
                                                     specified_start_date.day)
                    elif self._check_if_subscription_date_today():
                        specified_date = date.today()
                        line._set_subscription_dates(specified_date.year, specified_date.month,
                                                     specified_date.day)
                    else:
                        line._set_subscription_dates_from_unit(entity_unit)

        # Create fulfillment task
        product_template = line.product_template_id
        subtask_model = product_template.fulfillment_model
        subtask = self.env[subtask_model].sudo().create({
            'name': name,
        })
        specialist_id = None
        if product_template.is_ar_filing:
            self._ar_data_from_variant()
            if entity_id.account_id.ar_filer_id:
                specialist_id = entity_id.account_id.ar_filer_id.id
        default_fulfillment_status = product_template.default_fulfillment_status
        fulfillment = self.env['cgs.fulfillment.workflow'].sudo().create(self._prepare_fulfillment_workflow({
            'name': name,
            'entity_id': entity_id.id,
            'order_line_id': line.id,
            'entity_unit_id': entity_unit_id,
            'subtask_model': subtask_model,
            'subtask_id': subtask.id,
            'status': default_fulfillment_status,
            'action_required_reason_id': (
                product_template.default_action_required_reason_id.id
                if default_fulfillment_status == 'action_required'
                else False
            ),
            'specialist_id': specialist_id
        }))
        subtask.parent_id = fulfillment.id
        line.fulfillment_workflow_id = fulfillment.id

        # Set Due Date if it is required, and there is a next filing date in the unit.
        if subtask.is_due_date_required and entity_unit.next_filing_date:
            subtask.due_date = entity_unit.next_filing_date


        self.fulfillment_workflow_id._change_entity_status()

    def _prepare_fulfillment_workflow(self, vals):
        """
        Handles the preparation process of the fulfillment workflow. 
        Override to apply AR Prepayment Logic using XML IDs for stability.
        """
        
        #  Check if current product matches AR criteria
        # matches if it has the is_ar_filing flag OR is in our specific list
        is_ar = self.product_template_id.is_ar_filing 
        # Apply Prepayment Logic
        if is_ar and self.order_id.payment_status not in ['paid', 'in_payment']:
            account = self.order_id.partner_id.parent_id or self.order_id.partner_id
            # Ensure we look at the implied (inherited) setting
            setting_record = account.implied_ar_pre_payment_required
            setting_value = setting_record.value
            require_payment = False
            
            if setting_value == 'yes':
                require_payment = True
            elif setting_value == 'no_one_k' and self.state_cost > 1000:
                require_payment = True
            elif setting_value == 'no_ten_k' and self.state_cost > 10000:
                require_payment = True
            if require_payment:
                reason = self.env.ref('cgs_fulfillment.AR_reason_payment_req', raise_if_not_found=False)
                vals.update({
                    'status': 'action_required',
                    'action_required_reason_id': reason.id if reason else False
                })
        return vals

    def _send_ar_info(self):
        template = self.env.ref('cgs.email_template_ar_action')
        result = self.order_id.message_post_with_template(template.id, composition_mode='comment',
                                                          email_layout_xmlid="mail.mail_notification_light")

    def _cancel(self, cancel_unit=True):
        line = self
        # cancel fulfillment workflow
        fulfillment = line.fulfillment_workflow_id
        if fulfillment:
            if fulfillment.status != 'cancelled':
                fulfillment.status = 'cancelled'

            # update entity unit status to cancelled only if unit is in pending status
            if cancel_unit:
                if fulfillment.entity_unit_id and fulfillment.entity_unit_id._is_pending():
                    fulfillment.entity_unit_id.status = 'cancelled'

        if line.dba_id and line.dba_id.status == 'pending':
            line.dba_id.status = 'cancelled'

        if line.boat_id and line.boat_id.status == 'pending':
            line.boat_id.status = 'cancelled'

    @api.model
    def create(self, vals):
        result = super(SaleOrderLine, self).create(vals)
        if result.order_id.state == 'sale' and vals.get('display_type') != 'line_section':
            result._create_entity_data()
            result._create_fulfillment()
        return result

    def write(self, vals):
        result = super().write(vals)
        for record in self:
            if 'product_uom_qty' in vals and vals['product_uom_qty'] == 0:
                if record.order_id.state == 'sale' and not record.display_type:
                    record._cancel(False)
                fulfillment = record.fulfillment_workflow_id
                if fulfillment:
                    fulfillment.is_ribbon = False
                    fulfillment.send_notification_to_partner(event='order-line-cancelled')
        return result

    def _check_if_subscription_date_today(self):
        compatible_order_lines = self.env['product.template'].search(
            [("subscription_type", "not in", ["none", False])]
        )
        compatible_order = True
        # if wwi, return false  https://corpcreations.atlassian.net/browse/AGRF-3692
        if self._is_calendar_subscription():
            compatible_order = False
        else:
            for order_line in self.order_id.order_line:
                if order_line.display_type != 'line_section' and order_line.product_template_id not in compatible_order_lines:
                    compatible_order = False
                    break
        return compatible_order

    def cosmos_report_export(self, send_failed_lines=False, is_manual=False, batch_size=False):
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        worksheet = workbook.add_worksheet("Order Lines")

        bold_format = workbook.add_format({'bold': True})

        headers = ['RowType', 'RegistryCode', 'ClientCode', 'BillingCode', 'Description',
                   'BillingDate', 'Units', 'ChargeAmount', 'ServiceCode', 'JobNumber',
                   'OrigSystem', 'ExternalUniqueReference', 'ReasonCode',
                   'ParentSourceDataCode', 'ClassCode', 'Jurisdiction',
                   'UserField2', 'UserField3', 'UserField4', 'UserField5', 'UserField6', 'UserField7',
                   'UserField8', 'UserField9', 'UserField10', 'UserField11', 'UserField12', 'UserField13']


        for col_num, header in enumerate(headers):
            worksheet.write(0, col_num, header, bold_format)

        start_date = None
        end_date = None

        if send_failed_lines:
            domain_search = [('is_cosmos_failed', '=', True)]

        else:
            start_date, end_date = get_month(subtract(date.today(), months=1))
            domain_search = [
                ('fulfillment_status', '=', 'complete'),
                ('fulfillment_status_updated_timestamp', '>=', start_date),
                ('fulfillment_status_updated_timestamp', '<=', end_date),
                ('is_cosmos_failed', '=', False),
                ('date_sent_to_cosmos', '=', False)
            ]

        config = self.env['ir.config_parameter'].sudo()
        company_ids_to_process = [i for i in
                                  map(int, config.get_param('cgs.cosmos_report_allowed_company_ids').split(','))]
        domain_search += [('company_id', 'in', company_ids_to_process)]

        order_lines = self.env['sale.order.line'].search(domain_search, limit=batch_size, order='fulfillment_status_updated_timestamp desc')
        if not order_lines:
            _logger.error(
                "No matching sale.order.line records found for Cosmos export. "
                "Domain used: %s", domain_search
            )
            if not is_manual:
                return False, False, False, False, False
            raise exceptions.UserError("No matching line item records found for Cosmos export.")

        #Date range of records
        if not start_date or not end_date:
            first_record = order_lines[0]
            last_record = order_lines[-1]

            first_ts = first_record.fulfillment_status_updated_timestamp
            last_ts = last_record.fulfillment_status_updated_timestamp

            if first_ts and last_ts:
                start_date = start_of(last_ts, "month")
                end_date = end_of(first_ts, "month")

        col_values = {'RowType': 'H', 'ServiceCode': 'MC', 'BillingCode': 'DS', 'ClientCode': start_date and start_date.strftime("%Y%m%d"),
                      "Description": start_date and start_date.strftime("%Y%m%d"),"BillingDate": end_date and end_date.strftime("%Y%m%d")}
        self._write_row(worksheet, headers, 1, col_values)

        start_row = 2
        valid_order_lines = self.browse()
        for line in order_lines:
            try:
                fees = {'service_fee': 'RATF', 'base_cost': 'RASF', 'expedite_cost': 'RASF', 'discount': 'RATF'}
                col_values = {
                    'RowType': 'B',
                    'ClientCode': line.account_id.number,
                    'Description': line.product_template_id.name + '|' + line.entity_id.name,
                    'JobNumber': line.order_id.name,
                    'Jurisdiction': line.jurisdiction_id.name
                }
                valid_cosmos_line=False
                for i in fees.keys():
                    charge_amount = -line[i] if i == 'discount' else line[i]
                    billing_code = fees[i]
                    if charge_amount:
                        col_values['ChargeAmount'] = charge_amount
                        col_values['BillingCode'] = billing_code
                        self._write_row(worksheet, headers, start_row, col_values)
                        valid_cosmos_line=True
                        start_row += 1

                if valid_cosmos_line:
                    valid_order_lines+=line

            except Exception as e:
                line.write({
                    'is_cosmos_failed': True
                })
                _logger.error("%s", e)

        col_values = {
            'RowType': 'T',
            'RegistryCode': start_row-2,
            'ClientCode': 0,
            'ChargeAmount': sum(valid_order_lines.mapped('price_total'))
        }
        self._write_row(worksheet, headers, start_row, col_values)

        workbook.close()
        output.seek(0)
        xlsx_data = output.read()
        output.close()

        filename = f'Cosmos_Export_{fields.Datetime.now().strftime("%Y%m%d")}.xlsx'
        return xlsx_data, filename, start_date, end_date, valid_order_lines


    @staticmethod
    def _write_row(worksheet, headers, row_num, col_values):
        for col_index in range(0, len(headers)):
            col_value = col_values.get(headers[col_index], '')
            worksheet.write(row_num, col_index, str(col_value))

    def _send_cosmos_file(self, is_manual=False, send_failed_lines=False, batch_size=False):
        xlsx_data, filename, start_date, end_date, valid_order_lines = self.cosmos_report_export(send_failed_lines=send_failed_lines, is_manual=False,  batch_size=batch_size)
        if not valid_order_lines:
            _logger.error(
                "No matching sale.order.line records found for Cosmos export."
            )
            if not is_manual:
                return True
            raise exceptions.UserError("No matching line item records found for Cosmos export.")
        config = self.env['ir.config_parameter'].sudo()
        cosmos_email_recipients = config.get_param('cgs.cosmos_report_receiver_email')
        try:
            attachment = self.env['ir.attachment'].create({
                'name': filename,
                'type': 'binary',
                'datas': base64.b64encode(xlsx_data),
                'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                'res_model': self._name,
                'res_id': self.id,
            })

            template = self.env.ref('cgs_fulfillment.email_template_cosmos_report')
            if attachment:
                template.attachment_ids = attachment

            ctx={
                "email_to": cosmos_email_recipients,
                "is_manual": is_manual,
                "notif_layout": 'mail.mail_notification_light'
            }
            if not is_manual:
                ctx['start_date'] = start_date
                ctx['end_date'] = end_date

            template.with_context(ctx).send_mail(self.id, force_send=True)
            valid_order_lines.write({
                'date_sent_to_cosmos': fields.Datetime.now(),
                'is_cosmos_failed': False
            })

        except Exception as e:
            _logger.error("Send Cosmos Report via Email failed %s", e)
            valid_order_lines.write({'is_cosmos_failed': True})
