import logging
import time

from odoo import fields, models, api, Command
from odoo.exceptions import UserError, ValidationError
from odoo.addons.cgs.const import JURISDICTION_ATTR_NAME, PRODUCT_NAME_AUDIT, THIRTEEN_MINUTES
import base64
import xlrd
from io import BytesIO
import uuid

_logger = logging.getLogger(__name__)


class CgsOrderWizardAuditSelection(models.TransientModel):
    _name = 'cgs.order.wizard.audit.selection'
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

    show_manual_fields = fields.Boolean(string='Show Manual Fields', compute='_compute_show_manual_fields')

    entity_type = fields.Selection(selection='_get_type_values', compute='_compute_entity_type', store=True)
    matter_number = fields.Char(string="Matter Number")

    entity_id = fields.Many2one('cgs.entity', string="Entity")
    entity_name = fields.Char(string="Entity")

    status = fields.Selection(related='entity_id.status')

    line_item_ids = fields.One2many(
        'cgs.order.wizard.audit.line.item',
        'wizard_id',
        string='Line Items'
    )

    summary = fields.One2many(
        'cgs.order.wizard.audit.summary',
        'wizard_id',
        string='Summary',
    )

    success = fields.One2many(
        'cgs.order.wizard.audit.summary',
        'wizard_id',
        string='Summary',
        domain=[('is_success', '=', True)]
    )

    failed = fields.One2many(
        'cgs.order.wizard.audit.summary',
        'wizard_id',
        string='Summary',
        domain=[('is_success', '=', False)]
    )

    is_line_item_present = fields.Boolean(
        compute='_compute_is_line_item_present',
        store=False  # optional, since you only need it for UI
    )

    jurisdiction_domestic_id = fields.Many2one(
        comodel_name='product.template.attribute.value',
        string='Domestic',
        domain=lambda self: f"""[('attribute_id.name', '=', 'Jurisdiction'),
            ('product_tmpl_id.id', '=', {self.env.ref(PRODUCT_NAME_AUDIT).id})]""",
        relation='cgs_audit_domestic_jurisdiction'
    )

    jurisdiction_foreign_ids = fields.Many2many(
        comodel_name='product.template.attribute.value',
        string='Foreign',
        domain=lambda self: f"""[('attribute_id.name', '=', 'Jurisdiction'),
            ('product_tmpl_id.id', '=', {self.env.ref(PRODUCT_NAME_AUDIT).id}),
            ('id', '!=', jurisdiction_domestic_id)]""",
        relation='cgs_audit_foreign_jurisdiction'
    )

    nationwide = fields.Boolean(default=False)

    file_upload = fields.Binary(
        string="Upload File",
        attachment=True
    )
    file_name = fields.Char(string="File Name")

    success_count = fields.Integer(string='Success Count', compute='_compute_success_count')
    failed_count = fields.Integer(string='Failed Count', compute='_compute_failed_count')

    @classmethod
    def _job_prepare_context_before_enqueue_keys(cls):
        return {'use_background_job', 'name', 'link_id', 'record_model_id'}

    @api.depends('success')
    def _compute_success_count(self):
        for record in self:
            record.success_count = len(record.success)

    @api.depends('entity_id')
    def _compute_entity_type(self):
        for record in self:
            record.entity_type = record.entity_id.entity_type if record.entity_id else record.entity_type or False

    @api.depends('failed')
    def _compute_failed_count(self):
        for record in self:
            record.failed_count = len(record.failed)

    @api.depends('selection_type')
    def _compute_show_manual_fields(self):
        for record in self:
            record.show_manual_fields = record.selection_type == 'manual'

    @api.onchange('selection_type')
    def _onchange_selection_type(self):
        self._compute_show_manual_fields()

    @api.depends('line_item_ids')
    def _compute_is_line_item_present(self):
        for record in self:
            record.is_line_item_present = bool(record.line_item_ids)

    @api.onchange('jurisdiction_domestic_id')
    def _onchange_jurisdiction_domestic_id(self):
        if self.jurisdiction_domestic_id and self.jurisdiction_domestic_id.id in self.jurisdiction_foreign_ids.ids:
            # here the foreign ids return NewId. So removing the item after filtering based on name.
            self.jurisdiction_foreign_ids -= self.jurisdiction_foreign_ids.filtered(
                lambda r: r._origin == self.jurisdiction_domestic_id
            )

    @api.onchange('nationwide')
    def _onchange_nationwide(self):
        us_state_names = self.env.ref("base.us").state_ids.mapped("name")
        if self.nationwide:
            jurisdiction_ids = self.env['product.template.attribute.value'].search(
                [('attribute_id.name', '=', 'Jurisdiction'),
                 ('product_tmpl_id.id', '=', self.env.ref(PRODUCT_NAME_AUDIT).id),
                 ('id', '!=', self.jurisdiction_domestic_id.id),
                 ('id', 'not in', self.jurisdiction_foreign_ids.ids),
                 ('name', 'in', us_state_names),
                 ])
            self.jurisdiction_foreign_ids += jurisdiction_ids
        else:
            self.jurisdiction_foreign_ids -= self.jurisdiction_foreign_ids.filtered(
                lambda r: r.name in us_state_names
            )

    @api.onchange('entity_id')
    def _onchange_entity_id(self):
        audit_product_id = self.env.ref(PRODUCT_NAME_AUDIT).id
        self.jurisdiction_foreign_ids = self.jurisdiction_domestic_id = None
        foreign_units = self.entity_id.unit_ids.filtered(lambda unit: unit.filing_type == 'foreign')
        if self.entity_id.domestic_jurisdiction_id:
            self.jurisdiction_domestic_id = self.env['product.template.attribute.value'].search([
                ('attribute_id.name', '=', JURISDICTION_ATTR_NAME),
                ('product_tmpl_id.id', '=', audit_product_id),
                ('product_attribute_value_id', '=', self.entity_id.domestic_jurisdiction_id.name)
            ], limit=1)
        if foreign_units:
            self.jurisdiction_foreign_ids = self.env['product.template.attribute.value'].search([
                ('attribute_id.name', '=', JURISDICTION_ATTR_NAME),
                ('product_tmpl_id.id', '=', audit_product_id),
                ('product_attribute_value_id.name', 'in', foreign_units.mapped('jurisdiction_id.name'))
            ])

    def action_add_line_item(self):
        self.ensure_one()

        # Create line items
        line_commands = []

        # Domestic jurisdiction
        if self.jurisdiction_domestic_id:
            line_commands.append(fields.Command.create({
                'entity_id': self.entity_id.id,
                'entity_name': self.entity_name,  # Better to get from relation
                'entity_type': self.entity_type,
                'matter_number': self.matter_number,
                'jurisdiction_id': self.jurisdiction_domestic_id.id,
                'filing_type_text': 'domestic'
            }))

        # Foreign jurisdictions
        for jurisdiction in self.jurisdiction_foreign_ids:
            line_commands.append(fields.Command.create({
                'entity_id': self.entity_id.id,
                'entity_name': self.entity_name,  # Better to get from relation
                'entity_type': self.entity_type,
                'matter_number': self.matter_number,
                'jurisdiction_id': jurisdiction.id,
                'filing_type_text': 'foreign'
            }))

        self.write({'line_item_ids': line_commands})

        # Update the line items without closing the wizard
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
            'context': dict(self.env.context)
        }

    def _get_type_values(self):
        entity_model = self.env['cgs.entity']
        return entity_model._get_type_values()

    def _prepare_audit_info_data(self, order, line_item_id, jurisdiction_ptav_id):
        return {
            'entity_name': line_item_id.entity_name,
            'entity_type': line_item_id.entity_type,
            'entity_id': line_item_id.entity_id.id if line_item_id.entity_id else None,
            'matter_number': line_item_id.matter_number,
            'jurisdiction_id': jurisdiction_ptav_id.id,
            'filing_type': line_item_id.filing_type_text,
            'state_file_number': line_item_id.state_id,
            'date_of_formation': line_item_id.date_of_formation,
            'date_of_qualification': line_item_id.date_of_qualification,
            'forced_name': line_item_id.forced_name,
            'order_id': order.id,
            'audit_services': [Command.set(order.audit_config_id.audit_services.ids)]
        }

    def create_audit_lines(self, order_id, success_count=0, failure_count=0, time_limit=THIRTEEN_MINUTES,
                           add_lines=False):
        start = time.time()
        audit_product_template_id = self.env.ref("cgs.product_template_audit")
        self = self.with_company(order_id.company_id.id)
        for line_item_id in self.line_item_ids.filtered(lambda line: not line.order_line_created):
            # Create audit info.
            try:
                jurisdiction_ptav_id = line_item_id.jurisdiction_id
                if not jurisdiction_ptav_id:
                    jurisdiction_ptav_id = self.env['product.template.attribute.value'].search(
                        [
                            ('attribute_id.name', '=', JURISDICTION_ATTR_NAME),
                            ('name', '=', line_item_id.jurisdiction_name),
                            ('product_tmpl_id', '=', audit_product_template_id.id)
                        ]
                    )

                audit_info = self.env['cgs.audit.info'].create(
                    self._prepare_audit_info_data(order_id, line_item_id, jurisdiction_ptav_id)
                )
                # Create Sale order line
                line = order_id.with_company(order_id.company_id.id)._create_order_line(
                    audit_product_template_id.name,
                    jurisdiction=jurisdiction_ptav_id,
                    filing_speed_name='Routine',
                    entity_type=line_item_id.entity_type,
                    default={'audit_info_id': audit_info.id})
                audit_info.order_line_id = line.id
                self.env.cr.commit()
                success_count += 1
            except Exception as e:
                _logger.info(f"EXCEPTION WHILE CREATING AUDIT LINE ITEM({line_item_id}) : {e}")
                self.env.cr.rollback()
                failure_count += 1

            line_item_id.order_line_created = True

            if time_limit and (time.time() - start) > time_limit:
                _logger.info(
                    f"Time limit reached! Processed {success_count} success / {failure_count} failed so far. "
                    f"Enqueuing again."
                )
                # Enqueue a new job for remaining orders
                self.with_delay().create_audit_lines(
                    order_id,
                    success_count=success_count,
                    failure_count=failure_count,
                )
                return

        # Activate the order and notify the user
        order_id.active = True
        message_type = "Updated" if add_lines else "Created"
        description = "New line items were added to order" if add_lines else "Audit quote creation complete"
        order_id.user_id.send_user_notification(
            f"Audit Quote {message_type}",
            f"{description}: {order_id.name}")
        _logger.info(
            f"Completed create_audit_lines! Total Success: {success_count},"
            f" Failures: {failure_count}, Total: {success_count + failure_count}"
        )

    def action_create_audit_quote(self):
        account_id = self.wizard_id.ordered_for_id
        project_id = self.wizard_id.entity_wizard_id.project_id
        configuration = self.wizard_id.configuration_wizard_id

        if project_id:
            unmanaged_entity_name = project_id.display_name
        else:
            dt = fields.Datetime.to_datetime(self.wizard_id.create_date)
            number = int(dt.strftime('%y%m%d%H%M%S'))
            unmanaged_entity_name = f'Audit - {account_id.name} - {number}'

        # Create Un-managed-entity
        entity = self.env['cgs.entity'].get_or_create_unmanaged_entity(account_id, unmanaged_entity_name)

        # Creating audit Config
        audit_config_id = self.env['cgs.audit.order.config'].create({
            'audit_services': [Command.set(configuration.audit_services.ids)]
        })

        # Creating the audit quote
        values = self.wizard_id._get_account_values()
        values['entity_id'] = entity.id
        values['order_line'] = []
        values['project_id'] = project_id.id if project_id else None
        values['order_priority'] = configuration.order_priority
        values['audit_config_id'] = audit_config_id.id
        # Create the order in inactive status so that it will be hidden from user till line items are created.
        values['active'] = False
        order_id = self.env['sale.order'].create(values)
        ctx = {
            "use_background_job": True,
            "name": 'Create Audit Quote',
            "link_id": f'{uuid.uuid4()}_{order_id.id}',
            "record_model_id": order_id
        }
        # Create order lines
        self.with_context(ctx).with_delay(priority=1).create_audit_lines(order_id=order_id)

        view_id = self.env.ref('cgs_audit.view_cgs_audit_quote_confirmation').id
        return {
            'name': 'Audit Quote',
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'cgs.audit.quote.confirmation',
            'target': 'new',
            'view_id': view_id,
            'context': {
                'default_description': "Your request will be processed in the background, and you will "
                                       "receive a notification once the background job is complete"
            }
        }

    def add_line_items_to_existing_order(self):
        if not len(self.line_item_ids):
            raise UserError("Please create line items.")
        context = self._context.copy()
        order_id = self.env['sale.order'].browse([context.get("order_id")])
        if not context.get("is_audit_order_wizard") or not order_id:
            raise ValidationError('Invalid action')

        ctx = {
            "use_background_job": True,
            "name": 'Create Audit Quote',
            "link_id": f'{uuid.uuid4()}_{order_id.id}',
            "record_model_id": order_id
        }
        # Create order lines
        self.with_context(ctx).with_delay(priority=1).create_audit_lines(order_id=order_id, add_lines=True)
        view_id = self.env.ref('cgs_audit.view_cgs_audit_quote_confirmation').id
        return {
            'name': 'Audit Quote',
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'cgs.audit.quote.confirmation',
            'target': 'new',
            'view_id': view_id,
            'context': {
                'default_description': "Your request will be processed in the background, and you will "
                                       "receive a notification once the background job is complete"
            }
        }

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

    def _prepare_line_command(self, row, date_mode):
        return {
            'entity_name': row[0].value,
            'entity_type': row[1].value,
            'matter_number': self.convert_cell_value_to_string(row[4].value),
            'jurisdiction_name': row[2].value,
            'filing_type_text': row[3].value.lower(),
            'state_id': self.convert_cell_value_to_string(row[5].value),
            'date_of_formation': self.parse_excel_date(row[6].value, date_mode),
            'date_of_qualification': self.parse_excel_date(row[7].value, date_mode),
            'forced_name': row[8].value,
        }

    def _process_xls_sheet(self, sheet, date_mode):
        self.summary.unlink()

        line_items_to_create = []
        line_commands = []

        for row_idx in range(1, sheet.nrows):
            row = sheet.row(row_idx)
            entity_name = row[0].value
            entity_type = row[1].value
            jurisdiction = row[2].value
            filing_type = row[3].value

            is_success = True
            if not jurisdiction or not entity_name or not filing_type or not entity_type:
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
                line_commands.append(fields.Command.create(
                    self._prepare_line_command(row, date_mode)
                ))

        if line_items_to_create:
            sorted_items = sorted(
                (cmd for cmd in line_items_to_create if cmd[0] == 0),
                key=lambda cmd: cmd[2].get('jurisdiction') or ''
            )
            self.write({'summary': sorted_items})

        if line_commands:
            self.write({'line_item_ids': line_commands})

    def set_unit_count(self, data, jurisdiction):
        if jurisdiction in data:
            data[jurisdiction] += 1
        else:
            data[jurisdiction] = 1
        return data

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
        if not len(self.line_item_ids):
            raise UserError("Please create line items.")
        context = self._context.copy()
        context['default_account_id'] = self.account_id.id
        return self.wizard_id._navigate_configuration(context)

    def action_clear_fields(self):
        self.line_item_ids.unlink()
        context = self.env.context.copy()
        context['default_selection_type'] = 'manual'
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'view_mode': 'form',
            'target': 'new',
            'context': context,
        }

    def delete_uploaded_file(self):
        self.summary.unlink()
        self.line_item_ids.unlink()
        self.write({
            'file_upload': False,
            'success_count': 0,
            'failed_count': 0,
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

    def convert_cell_value_to_string(self, cell_value):
        if isinstance(cell_value, float) and cell_value.is_integer():
            cell_value = int(cell_value)
        return str(cell_value or '').strip()


class CgsOrderWizardAuditLineItem(models.TransientModel):
    _name = 'cgs.order.wizard.audit.line.item'
    _description = 'Audit Wizard Line Item'
    _transient_max_hours = 24

    wizard_id = fields.Many2one('cgs.order.wizard.audit.selection', required=True, ondelete='cascade')
    entity_id = fields.Many2one('cgs.entity', string='Entity', readonly=True)
    entity_name = fields.Char(string='Entity Name', readonly=True)
    entity_type = fields.Char(string='Entity Type', readonly=True)
    matter_number = fields.Char(string='Matter Number', readonly=True)
    jurisdiction_id = fields.Many2one('product.template.attribute.value', string='Jurisdiction', readonly=True)
    filing_type_text = fields.Char(string='Type', readonly=True)
    jurisdiction_name = fields.Char(string='Jurisdiction Name', readonly=True)
    state_id = fields.Char(string='State ID', readonly=True)
    date_of_formation = fields.Date(string='Date Of Formation', readonly=True)
    date_of_qualification = fields.Date(string='Date Of Qualification', readonly=True)
    forced_name = fields.Char(string='Forced Name', readonly=True)
    order_line_created = fields.Boolean(default=False)


class CgsAuditSummary(models.TransientModel):
    _name = 'cgs.order.wizard.audit.summary'
    _description = 'Cgs Audit Summary'

    wizard_id = fields.Many2one('cgs.order.wizard.audit.selection', required=True, ondelete='cascade')
    jurisdiction = fields.Char(string="Jurisdiction", required=True)
    unit_count = fields.Integer(string="Unit", default=0)
    is_success = fields.Boolean(string="Is Success", default=False)
