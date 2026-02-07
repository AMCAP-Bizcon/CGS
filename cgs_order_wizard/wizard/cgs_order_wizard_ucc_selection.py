import logging
from odoo import fields, models, api, Command
from odoo.exceptions import UserError, ValidationError
from odoo.addons.cgs.const import THIRTEEN_MINUTES, JURISDICTION_ATTR_NAME, SUB_JURISDICTION_ATTR_NAME, \
    JURISDICTION_TYPE_ATTR_NAME, TIMEFRAME_SELECTION
from odoo.addons.cgs_order_wizard.const import UCC_COPY
import base64
import time
import xlrd
from io import BytesIO
import uuid
import json

_logger = logging.getLogger(__name__)


class CgsOrderWizardUCCSelection(models.TransientModel):
    _name = 'cgs.order.wizard.ucc.selection'
    _inherit = 'cgs.order.wizard.base'
    _description = 'Manual upload or Bulk upload'
    _transient_max_hours = 24

    state = fields.Selection(default='entity_units')

    # TODO : Enable and default to manual once the existing entity future stories are done
    selection_type = fields.Selection(
        selection=[('manual', 'Manual'), ('bulk', 'Bulk')],
        default='bulk',
        string="How would you like to add entities/units?"
    )

    line_item_ids = fields.One2many(
        'cgs.order.wizard.ucc.line.item',
        'wizard_id',
        string='Line Items'
    )

    summary = fields.One2many(
        'cgs.order.wizard.ucc.summary',
        'wizard_id',
        string='Summary',
    )

    success = fields.One2many(
        'cgs.order.wizard.ucc.summary',
        'wizard_id',
        string='Summary',
        domain=[('is_success', '=', True)]
    )

    failed = fields.One2many(
        'cgs.order.wizard.ucc.summary',
        'wizard_id',
        string='Summary',
        domain=[('is_success', '=', False)]
    )

    is_line_item_present = fields.Boolean(
        compute='_compute_is_line_item_present',
        store=False
    )

    success_count = fields.Integer(string='Success Count', compute='_compute_success_count')
    failed_count = fields.Integer(string='Failed Count', compute='_compute_failed_count')

    file_upload = fields.Binary(
        string="Upload File",
        attachment=True
    )
    file_name = fields.Char(string="File Name")

    is_ucc_order_wizard = fields.Boolean()

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        res['is_ucc_order_wizard'] = self.env.context.get('is_ucc_order_wizard', False)
        return res

    @api.depends('success')
    def _compute_success_count(self):
        for record in self:
            record.success_count = len(record.success)

    @api.depends('failed')
    def _compute_failed_count(self):
        for record in self:
            record.failed_count = len(record.failed)

    @api.depends('line_item_ids')
    def _compute_is_line_item_present(self):
        for record in self:
            record.is_line_item_present = bool(record.line_item_ids)

    def _get_type_values(self):
        entity_model = self.env['cgs.entity']
        return entity_model._get_type_values()

    def action_previous(self):
        return self.wizard_id._navigate_entity()

    def action_upload_file(self):
        # Retrieve the uploaded file data
        file_data = self.file_upload
        if not file_data:
            raise UserError("No file selected for upload.")

        file_content = BytesIO(base64.b64decode(file_data))

        file_name = "uploaded_file.xls"  # Default file name (if not passed through context)
        file_extension = file_name.split('.')[-1].lower()

        if file_extension != 'xls':
            raise UserError("Please upload a valid Excel file (.xls).")

        try:
            workbook = xlrd.open_workbook(file_contents=file_content.read())
            date_mode = workbook.datemode
            sheet = workbook.sheet_by_index(0)
            self._process_xls_sheet(sheet, date_mode)

        except Exception as e:
            raise UserError(f"Error opening Excel file: {str(e)}")

        return {
            'name': 'Add Entities/Units',
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
            'context': dict(self.env.context)
        }

    def _process_xls_sheet(self, sheet, date_mode):
        line_items_to_create = []
        line_commands = []
        allowed_timeframe_values = [item[0] for item in TIMEFRAME_SELECTION]

        for row_idx in range(1, sheet.nrows):
            row = sheet.row(row_idx)
            service = row[0].value
            copies = row[1].value
            search_term = row[2].value
            jurisdiction = row[3].value
            sub_jurisdiction = row[4].value
            jurisdiction_type = row[5].value
            search_reference = row[6].value if row[6].value else False
            timeframe = str(int(float(row[7].value))) if row[7].value and str(
                int(float(row[7].value))) in allowed_timeframe_values else False
            from_date = self.parse_excel_date(row[8].value, date_mode) if row[8].value else False
            through_date = self.parse_excel_date(row[9].value, date_mode) if row[9].value else False

            is_success = True
            if not search_term or not jurisdiction or not sub_jurisdiction or not jurisdiction_type:
                is_success = False

            existing_line = next(
                (item for item in line_items_to_create if
                 item[2]['jurisdiction'] == jurisdiction and item[2]['is_success'] == is_success),
                None
            )

            if existing_line:
                existing_line[2]['unit_count'] += 1
            else:
                line_item_values = {
                    'jurisdiction': jurisdiction,
                    'unit_count': 1,
                    'is_success': is_success
                }
                line_items_to_create.append(fields.Command.create(line_item_values))

            if is_success:
                line_commands.append(fields.Command.create({
                    'service': service,
                    'copies': copies,
                    'search_term': search_term,
                    'jurisdiction': jurisdiction,
                    'sub_jurisdiction': sub_jurisdiction,
                    'jurisdiction_type': jurisdiction_type,
                    'search_reference': search_reference,
                    'timeframe': timeframe,
                    'from_date': from_date,
                    'through_date': through_date,
                }))

        if line_items_to_create:
            sorted_items = sorted(
                (cmd for cmd in line_items_to_create if cmd[0] == 0),
                key=lambda cmd: cmd[2].get('jurisdiction') or ''
            )
            self.write({'summary': sorted_items})

        if line_commands:
            self.write({'line_item_ids': line_commands})

    def parse_excel_date(self, val, datemode):
        try:
            if isinstance(val, float) or isinstance(val, int):
                val = xlrd.xldate.xldate_as_datetime(val, datemode)
            elif isinstance(val, str):
                val = fields.Date.from_string(val)
            return val.strftime('%Y-%m-%d')
        except Exception:
            pass

    def action_next(self):
        context = self._context.copy()
        if 'wizard_states' in context:
            if self.selection_type == 'bulk':
                context['wizard_states'] = [item for item in context['wizard_states'] if item[0] != 'services']
                return self.wizard_id._navigate_ucc_addons(context)
            else:
                if not any(item[0] == 'services' for item in context['wizard_states']):
                    for index, item in enumerate(context['wizard_states']):
                        if item[0] == 'configuration':
                            context['wizard_states'].insert(index, ('services', 'Services'))
                            break
                    else:
                        context['wizard_states'].append(('services', 'Services'))
                return self.wizard_id._navigate_add_service(context)

    def action_clear_fields(self):
        context = self._context.copy()
        context['default_wizard_id'] = self.wizard_id.id
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'view_mode': 'form',
            'target': 'new',
            'context': context,
        }

    def delete_uploaded_file(self):
        self.write({
            'file_upload': False,
        })
        return {
            'name': 'Add Entities/Units',
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
            'context': dict(self.env.context)
        }

    def action_create_bulk_ucc_order_lines(self, order_id, add_lines=False):
        ctx = {
            "use_background_job": True,
            "name": 'Create UCC Quote',
            "link_id": f'{uuid.uuid4()}_{order_id.id}',
            "record_model_id": order_id
        }
        self = self.with_company(order_id.company_id.id)

        self.with_context(ctx).with_delay(priority=1).create_ucc_lines(order_id=order_id, add_lines=add_lines)

    def create_ucc_lines(self, order_id, success_count=0, failure_count=0, time_limit=None, add_lines=False, background_job=None):
        start = time.time()
        # To make the time limit configurable without code changes, a system parameter is needed.
        time_limit = time_limit or int(self.env["ir.config_parameter"].sudo().get_param("create_ucc_lines.time_limit", THIRTEEN_MINUTES))
        # Use the previous uuid if any, to prevent rase-effect
        if not background_job:
            background_job = self.env['cgs.background.jobs'].search([
                ('job_ids.uuid', '=', self.env.context.get('job_uuid'))
            ], limit=1)
        for line_item_id in self.line_item_ids.filtered(lambda line: not line.order_line_created):
            try:
                product = self.find_product(line_item_id.service, line_item_id)

                if not product:
                    message = self.get_product_not_found_message(line_item_id.service, line_item_id)
                    self.add_failed_record(background_job, message, line_item_id)
                    _logger.warning("Product %s not found for line %s", line_item_id.service, str(line_item_id.read(["jurisdiction", "sub_jurisdiction", "jurisdiction_type"])[0]))
                    continue

                search_term = self.create_search_term(line_item_id)

                order_id._create_order_line(line_item_id.service,
                                                                                 product=product,
                                                                                 search_term_id=search_term.id,
                                                                                 filing_speed_name='Routine')

                if line_item_id.copies.lower() == 'y':
                    ucc_copy_product = self.find_product(UCC_COPY, line_item_id)

                    if not ucc_copy_product:
                        message = self.get_product_not_found_message(UCC_COPY, line_item_id)
                        self.add_failed_record(background_job, message, line_item_id)
                        _logger.warning("UCC_COPY not found for line %s", str(line_item_id.read(["jurisdiction", "sub_jurisdiction", "jurisdiction_type"])[0]))
                        continue

                    order_id._create_order_line(UCC_COPY,
                                                                                     product=ucc_copy_product,
                                                                                     search_term_id=search_term.id,
                                                                                     filing_speed_name='Routine')
                self.env.cr.commit()
                success_count += 1
            except Exception as e:
                _logger.exception(f"EXCEPTION WHILE CREATING UCC LINE ITEM ({line_item_id}) : {e}")
                self.env.cr.rollback()
                failure_count += 1
                self.add_failed_record(background_job, str(e)[:255], line_item_id)

            line_item_id.order_line_created = True
            _logger.info("line_item_id %s created for line %s", line_item_id.service, line_item_id)
            if time_limit and (time.time() - start) > time_limit:
                _logger.info(
                    f"Time limit reached! Processed {success_count} success / {failure_count} failed so far. "
                    f"Enqueuing again."
                )
                self.with_delay().create_ucc_lines(
                    order_id,
                    success_count=success_count,
                    failure_count=failure_count,
                    time_limit=time_limit,
                    background_job=background_job,
                )
                return

        self.with_delay().create_ucc_addons(order_id)

        order_id.active = True
        message_type = "Updated" if add_lines else "Created"
        description = "New line items were added to order" if add_lines else "UCC quote creation complete"
        order_id.user_id.send_user_notification(
            f"UCC Quote {message_type}",
            f"{description}: {order_id.name}")
        _logger.info(
            f"Completed create_bulk_ucc_order_lines! Total Success: {success_count},"
            f" Failures: {failure_count}, Total: {success_count + failure_count}"
        )

    def create_ucc_addons(self, order_id, success_count=0, failure_count=0, time_limit=THIRTEEN_MINUTES):
        start = time.time()
        addon_wizard = self.wizard_id.addon_wizard_id
        if addon_wizard and len(addon_wizard.addon_selection_ids):
            for addon in addon_wizard.addon_selection_ids.filtered(lambda line: not line.order_line_created):
                try:
                    search_term = self.create_search_term()
                    order_id._create_order_line(addon.add_on_name, jurisdiction=addon.jurisdiction_ptav_id,
                                                search_term_id=search_term.id)

                    addon.order_line_created = True
                    self.env.cr.commit()
                    success_count += 1
                except Exception as e:
                    _logger.info(f"EXCEPTION WHILE CREATING UCC LINE ITEM ({addon}) : {e}")
                    self.env.cr.rollback()
                    failure_count += 1

                if time_limit and (time.time() - start) > time_limit:
                    _logger.info(
                        f"Time limit reached! Processed {success_count} success / {failure_count} failed so far. "
                        f"Enqueuing again."
                    )
                    self.with_delay().create_ucc_addons(
                        order_id,
                        success_count=success_count,
                        failure_count=failure_count,
                    )
                    return

            description = "New line items (addons) were added to order"
            order_id.user_id.send_user_notification(
                f"UCC Addons Created",
                f"{description}: {order_id.name}")
            _logger.info(
                f"Completed create_ucc_addons! Total Success: {success_count},"
                f" Failures: {failure_count}, Total: {success_count + failure_count}"
            )

    def get_product_not_found_message(self, service, line_item_id):
        message = f"Unable to find product name: {service}, jurisdiction: {line_item_id.jurisdiction}, " \
                  f"sub jurisdiction: {line_item_id.sub_jurisdiction}, " \
                  f"jurisdiction_type: {line_item_id.jurisdiction_type}, " \
                  f"filing speed: Routine"
        return message

    def add_failed_record(self, background_job, exception_message, line_item_id):
        self.env['cgs.background.jobs.failed.records'].create({
            'job_id': background_job.id,
            'record': json.dumps({
                'service': line_item_id.service,
                'copies': line_item_id.copies,
                'search_term': line_item_id.search_term,
                'jurisdiction': line_item_id.jurisdiction,
                'sub_jurisdiction': line_item_id.sub_jurisdiction,
                'jurisdiction_type': line_item_id.jurisdiction_type,
                'search_reference': line_item_id.search_reference if line_item_id.search_reference else '',
                'timeframe': line_item_id.timeframe if line_item_id.timeframe else '',
                'from_date': line_item_id.from_date.isoformat() if line_item_id.from_date else '',
                'through_date': line_item_id.through_date.isoformat() if line_item_id.through_date else '',
            }),
            'exception_reason': exception_message
        })

    def find_product(self, service, line_item_id):
        product = self.env['product.product'].search([
            ('product_tmpl_id.name', '=', service),
            ('product_template_attribute_value_ids.name', '=', line_item_id.jurisdiction),
            ('product_template_attribute_value_ids.name', '=', line_item_id.sub_jurisdiction),
            ('product_template_attribute_value_ids.name', '=', line_item_id.jurisdiction_type),
            ('product_template_attribute_value_ids.name', '=', 'Routine')
        ])
        return product

    def create_search_term(self, line_item_id=None):
        search_term = self.env['search.term'].create({
            'name': line_item_id.search_term if line_item_id else False,
        })

        self.env['search.term.regarding.info'].create({
            'search_term_id': search_term.id,
            'name': line_item_id.search_reference if line_item_id else False,
            'ucc_regarding_from_date': line_item_id.from_date if line_item_id else False,
            'ucc_regarding_through_date': line_item_id.through_date if line_item_id else False,
            'copies': 'yes' if (line_item_id and line_item_id.copies and line_item_id.copies.lower() == 'y') else 'no',
            'timeframe': line_item_id.timeframe if line_item_id else False,
        })

        return search_term


class CgsOrderWizardUccLineItem(models.TransientModel):
    _name = 'cgs.order.wizard.ucc.line.item'
    _description = 'UCC Wizard Line Item'
    _transient_max_hours = 24

    wizard_id = fields.Many2one('cgs.order.wizard.ucc.selection', required=True, ondelete='cascade')
    service = fields.Char('Service')
    copies = fields.Char('Copies')
    search_term = fields.Char('Search Term')
    jurisdiction = fields.Char('Jurisdiction')
    sub_jurisdiction = fields.Char('Sub Jurisdiction')
    jurisdiction_type = fields.Char('Jurisdiction Type')
    search_reference = fields.Char('Search Reference')
    timeframe = fields.Char('Time Frame')
    from_date = fields.Date('From Date')
    through_date = fields.Date('Through Date')
    order_line_created = fields.Boolean(default=False)


class CgsUccSummary(models.TransientModel):
    _name = 'cgs.order.wizard.ucc.summary'
    _description = 'Cgs UCC Summary'

    wizard_id = fields.Many2one('cgs.order.wizard.ucc.selection', required=True, ondelete='cascade')
    jurisdiction = fields.Char(string="Jurisdiction", required=True)
    unit_count = fields.Integer(string="Unit", default=0)
    is_success = fields.Boolean(string="Is Success", default=False)
