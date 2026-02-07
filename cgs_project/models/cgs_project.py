import logging

from odoo import models, fields, api, exceptions
from odoo.addons.cgs_project.const import STATUS_SIGNIFICANCE
from odoo.addons.cgs.const import CRITERIA_ACCOUNT, ORDER_PRIORITY, CCP
import base64
import io
import xlsxwriter

_logger = logging.getLogger(__name__)


class CgsProject(models.Model):
    _name = 'cgs.project'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'CGS Project'
    _order = 'create_date desc'
    _check_company_auto = True
    _rec_name = 'display_name'
    _sql_constraints = [
        ('display_name_company_uniq', 'UNIQUE(display_name, company_id)', 'The project name must be unique within the company.')
    ]

    display_name = fields.Char(string='Internal Project Name', required=True, readonly=True,
                               compute='_compute_display_name', store=True)
    company_id = fields.Many2one('res.company', 'Company', required=False, tracking=True, index=True,
                                 default=lambda self: self.env.company.id)
    start_date = fields.Date(string='Start Date', required=False, tracking=True)
    deadline = fields.Date(string='Client Deadline', required=False, tracking=True)
    priority = fields.Selection(
        string="Priority",
        required=False,
        selection=ORDER_PRIORITY
    )
    order_ids = fields.One2many('sale.order', 'project_id', string='Orders', tracking=True)
    status = fields.Char(compute='_compute_project_status', store=True, string='Status')
    total_order_count = fields.Integer(compute='_compute_number_of_orders', string='Orders', required=False)
    linked_projects_count = fields.Integer(compute='_compute_number_of_linked_projects', string='Projects', required=False)

    business_goal = fields.Text(string="Project Notes")

    number = fields.Char(required=True, copy=False, readonly=True, default='New', string='Project #')

    account_id = fields.Many2one('res.partner', string='Account', domain=CRITERIA_ACCOUNT, required=False)
    account_type = fields.Selection(related='account_id.size', string='Account Type', store=True)

    type_id = fields.Many2one('cgs.project.type', required=True)
    type_name = fields.Char(related='type_id.name')
    name = fields.Char(string="Project Name")
    parent_id = fields.Many2one('cgs.project', string='Parent Project', tracking=True, default=None)

    evidence_delivery_preference = fields.Selection(
        selection=[
            ('at_order_completion', 'At Order Completion'),
            ('at_project_completion', 'At Project Completion'),
            ('at_line_item_completion', 'At Line Item Completion'),
            ('do_not_send', 'Do Not Send Evidence'),
        ],
        string='Evidence Delivery Preferences',
        default='at_project_completion',
        tracking=True,
        help="The Evidence delivery preferences allow evidence emails to be controlled at the project level"
    )
    evidence_email_to_ids = fields.Many2many(
        comodel_name='res.partner',
        relation='cgs_project_evidence_email_to_rel',
        column1='project_id',
        column2='partner_id',
        string='Evidence Email To',
        domain="[('cgs_type', '=', 'contact'), ('parent_id', '=', account_id)]"
    )
    evidence_email_cc_ids = fields.Many2many(
        comodel_name='res.partner',
        relation='cgs_project_evidence_email_cc_rel',
        column1='project_id',
        column2='partner_id',
        string='Evidence Email Cc',
        domain="[('cgs_type', '=', 'contact'), ('parent_id', '=', account_id)]"
    )
    evidence_attachment_format = fields.Selection(
        selection=[
            ('individual', 'Individual files'),
            ('zip', 'Zip file'),
        ],
        string='Evidence Attachment Format',
        default='individual',
        tracking=True
    )

    is_evidence_delivery_email_enable = fields.Boolean(compute='_compute_is_evidence_delivery_email_enable')

    @property
    def _is_evidence_delivery_email_enable(self):
        param_value = self.env['ir.config_parameter'].sudo().get_param('cgs_project.evidence_delivery_email_enable')
        return param_value == '1'

    @api.depends('name')
    def _compute_is_evidence_delivery_email_enable(self):
        is_enable = self._is_evidence_delivery_email_enable
        for record in self:
            record.is_evidence_delivery_email_enable = is_enable
    
    @api.onchange('account_id', 'evidence_email_to_ids', 'evidence_email_cc_ids')
    def _onchange_filter_recipients(self):
        """ Dynamically filters out selected contacts from the opposite field's dropdown """
        if not self.account_id:
            empty_domain = [('id', 'in', [])]
            return {
                'domain': {
                    'evidence_email_to_ids': empty_domain,
                    'evidence_email_cc_ids': empty_domain,
                }
            }

        base_domain = [('cgs_type', '=', 'contact'), ('parent_id', '=', self.account_id.id)]
        
        # Domain for the 'To' field: Must be a valid contact AND not in the 'CC' list
        to_domain = list(base_domain)
        if self.evidence_email_cc_ids:
            to_domain.append(('id', 'not in', self.evidence_email_cc_ids.ids))
            
        # Domain for the 'CC' field: Must be a valid contact AND not in the 'To' list
        cc_domain = list(base_domain)
        if self.evidence_email_to_ids:
            cc_domain.append(('id', 'not in', self.evidence_email_to_ids.ids))

        return {
            'domain': {
                'evidence_email_to_ids': to_domain,
                'evidence_email_cc_ids': cc_domain,
            }
        }

    @api.model
    def default_get(self, fields_list):
        """GALAXY-3822: Set default evidence preference based on business unit.
            Corporate Creations Partnerships (CCP) business unit defaults to 'do_not_send'
            since evidence is already sent via webhook for Partner API orders.
        """                
        defaults = super().default_get(fields_list)                
        if 'evidence_delivery_preference' in fields_list:                
            if not self._is_evidence_delivery_email_enable or \
            (self.env["res.company"].browse(defaults["company_id"]) if defaults.get("company_id") else self.env.company).business_unit == CCP:                                
                defaults['evidence_delivery_preference'] = 'do_not_send'
        return defaults

    def _get_next_number(self):
        seq = self.env['ir.sequence'].next_by_code('cgs.project')
        return seq

    @api.depends('type_id', 'account_id', 'name')
    def _compute_display_name(self):
        return super()._compute_display_name()

    def name_get(self):
        result = []
        for record in self:
            name_components = [record.type_id.name or f'Unknown ({record.id})']
            if record.account_id:
                name_components.append(record.account_id.name)
            if record.name:
                name_components.append(record.name)
            if record.number and record.number != 'New':
                name_components.append(record.number[-4:])
            result.append((record.id, ' - '.join(name_components)))
        return result

    @api.model
    def create(self, vals):
        # Borrowed this from how odoo handles sale.order naming/sequence
        if vals.get('number', 'New'):
            vals['number'] = self.env['ir.sequence'].next_by_code(self._name) or 'New'
        res = super().create(vals)
        return res
    
    
    def _check_evidence_delivery_on_project_complete(self):
        self.ensure_one()
        
        # Validations
        if not self.env['ir.config_parameter'].sudo().get_param('cgs_project.evidence_delivery_email_enable'):
            return
        if self.evidence_delivery_preference != 'at_project_completion':
            return

        # Collect Valid Workflows
        workflows = self.env['cgs.fulfillment.workflow']
        for order in self.order_ids:
            valid_lines = order.order_line.filtered(
                lambda l: l.fulfillment_workflow_id and 
                          l.fulfillment_workflow_id.status in ('ready_for_delivery', 'complete')
            )
            workflows |= valid_lines.mapped('fulfillment_workflow_id')
        if not workflows:
            return

        # Get Recipients
        to_emails = set()
        if self.evidence_email_to_ids:
            to_emails = set(self.evidence_email_to_ids.filtered(lambda p: p.email).mapped('email'))
        if not to_emails:
            _logger.warning(f"Project {self.name}: Skipping evidence email - No recipients found.")
            return
        cc_emails = set()
        if self.evidence_email_cc_ids:
            cc_emails = set(self.evidence_email_cc_ids.filtered(lambda p: p.email).mapped('email'))

        # Send
        try:
            workflows.with_delay(
                    description=f"Sending order evidence email for {self.name}",
                    identity_key=f"{self._name}({self.id}).send_evidence_email",
                )._send_evidence_email_bridge(
                    origin_record=self,
                    to_emails=list(to_emails),
                    cc_emails=list(cc_emails),
                )
        except Exception as e:
            error_msg = f"Project {self.name}: Failed to trigger evidence email automatically. Error: {str(e)}"
            _logger.exception(error_msg)
            # Notify user via Chatter on the Project
            self.message_post(body=error_msg)            

    @api.depends('order_ids.external_status')
    def _compute_project_status(self):
        for record in self:
            status = ''
            most_significant_status = 100
            for order in record.order_ids:
                external_status = order.external_status
                if external_status:
                    significance = STATUS_SIGNIFICANCE.get(external_status, 100)
                    if significance < most_significant_status:
                        most_significant_status = significance
                        status = external_status
                    if significance == 1:  # Found most significant status (usually Waiting for Client), so exit early
                        break
            
            if record.status != status:
                record.status = status
                if status == 'Complete':
                    record._check_evidence_delivery_on_project_complete()

    @api.depends('order_ids')
    def _compute_number_of_orders(self):
        for record in self:
            record.total_order_count = len(record.order_ids)

    @api.depends('parent_id')
    def _compute_number_of_linked_projects(self):
        for record in self:
            record.linked_projects_count = len(self.search([('parent_id', '=', record.id)]))

    def action_project_orders(self):
        self.ensure_one()
        return {
            'name': 'Orders',
            'view_mode': 'tree,form',
            'type': 'ir.actions.act_window',
            'res_model': 'sale.order',
            'domain': [('project_id', '=', self.id)],
            'context': self._context
        }

    def action_linked_projects(self):
        self.ensure_one()
        return {
            'name': 'Projects',
            'view_mode': 'tree,form',
            'type': 'ir.actions.act_window',
            'res_model': 'cgs.project',
            'domain': [('parent_id', '=', self.id)],
        }

    export_file = fields.Binary('Export File', readonly=True)
    export_filename = fields.Char('Filename')
    def audit_report_action(self):
            self.ensure_one()
            if self.type_id.name != 'Audit':
                raise exceptions.UserError("Audit Results Export is only available for Audit projects.")
            domain = [('order_id', 'in', self.order_ids.ids)]
            audit_records = self.env['cgs.fulfillment.audit'].search(domain)
            if not audit_records:
                raise exceptions.UserError("No fulfillment audit records found for export.")
            output = io.BytesIO()
            workbook = xlsxwriter.Workbook(output, {'in_memory': True})
            sheet = workbook.add_worksheet('Audit Fulfillment Data')
            bold = workbook.add_format({'bold': True})
            headers = [
                'Entity',
                'Forced Name',
                'Filing State',
                'Entity Type',
                'Document Number',
                'Date of Formation',
                'Date Qualified',
                'Filing Type',
                'Deadline',
                'Annual Report Status',
                'State Status',
                'Audit Notes',
                'AR Choice',
                'Order#',
            ]
            for col, header in enumerate(headers):
                sheet.write(0, col, header, bold)
            for row_idx, record in enumerate(audit_records, start=1):
                sheet.write(row_idx, 0, record.entity_name or '')
                sheet.write(row_idx, 1, record.audit_forced_name or '')
                sheet.write(row_idx, 2, record.jurisdiction_id.name or '')
                sheet.write(row_idx, 3, record.entity_type or '')
                sheet.write(row_idx, 4, record.state_file_number or '')
                sheet.write(row_idx, 5, str(record.filing_date) if record.filing_date else '')
                sheet.write(row_idx, 6, str(record.qualification_date) if record.qualification_date else '')
                sheet.write(row_idx, 7, record.filing_type or '')
                sheet.write(row_idx, 8, str(record.due_date) if record.due_date else '')
                sheet.write(row_idx, 9, record.audit_status or '')
                sheet.write(row_idx, 10, record.state_status or '')
                sheet.write(row_idx, 11, record.audit_notes or '')
                sheet.write(row_idx, 12, 'Yes' if record.ar_choice else 'No')
                sheet.write(row_idx, 13, record.order_id.name or '')
            workbook.close()
            output.seek(0)
            xlsx_data = output.read()
            output.close()
            self.export_file = base64.b64encode(xlsx_data)
            self.export_filename = f"{self.name}_audit_fulfillment_export.xlsx"
            return {
                'type': 'ir.actions.act_url',
                'url': f'/web/content/{self._name}/{self.id}/export_file?download=true',
                'target': 'self',
            }
