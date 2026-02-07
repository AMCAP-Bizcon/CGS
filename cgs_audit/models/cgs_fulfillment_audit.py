import logging

from odoo import api, fields, models, Command
from odoo.exceptions import ValidationError
from odoo.addons.cgs.const import ENTITY_UNIT_STATUSES, PRODUCT_NAME_AR, PRODUCT_NAME_CHANGE_OF_AGENT, PRODUCT_NAME_RA
from odoo.addons.cgs_audit.const import AUDIT_WORKFLOW_STATUS_SELECTION, AUDIT_STATUS_SELECTION, CONFIRM_SERVICE_STATUSES, VALID_AUDIT_STATUSES, ACTIVE_AUDIT_STATUSES
from odoo.addons.cgs_fulfillment.models.cgs_fulfillment_workflow import STATUS_SELECTION

_logger = logging.getLogger(__name__)

def safe_equal(a, b):
    return (a or '') == (b or '')


class CgsFulfillmentAudit(models.Model):
    _name = 'cgs.fulfillment.audit'
    _description = 'Storing the fulfillment information for audit order lines.'
    _inherit = ['mail.activity.mixin', 'mail.thread']
    _check_company_auto = True

    name = fields.Char(compute='_compute_name', store=True, tracking=True)
    audit_info_id = fields.Many2one("cgs.audit.info")
    order_line_id = fields.Many2one('sale.order.line', string='Order line', tracking=True)
    order_id = fields.Many2one('sale.order', related='order_line_id.order_id', store=True, string='Order',
                               readonly=True, tracking=True)
    project_id = fields.Many2one('cgs.project', related='order_id.project_id', store=True, string='Project',
                                 tracking=True)
    company_id = fields.Many2one(related='order_id.company_id', string='Company', store=True, readonly=True)
    account_id = fields.Many2one('res.partner', related='order_id.ordered_for_id', string='Account', store=True,
                                 readonly=True, tracking=True)
    parent_account = fields.Char(compute='_compute_parent_account')
    account_manager_id = fields.Many2one('res.users', related='order_id.user_id', store=True, string='Account Manager')
    item_number = fields.Char(related='order_line_id.item_number')
    entity_name = fields.Char(related="audit_info_id.entity_name", string="Audit Entity Name", readonly=False)
    entity_type = fields.Selection(related="audit_info_id.entity_type", readonly=False)
    filing_type = fields.Selection(related="audit_info_id.filing_type", readonly=False, required=True)
    jurisdiction_id = fields.Many2one(related="audit_info_id.jurisdiction_id", store=True)
    state_id = fields.Many2one(related="audit_info_id.state_id", store=True)
    filing_date = fields.Date(related="audit_info_id.date_of_formation", string="Date of Formation", readonly=False)
    qualification_date = fields.Date(related="audit_info_id.date_of_qualification", string="Date of Qualification",
                                     readonly=False)
    state_file_number = fields.Char(related="audit_info_id.state_file_number", readonly=False)
    audit_forced_name = fields.Char(related='audit_info_id.forced_name', string="Forced Name", readonly=False)
    matter_number = fields.Char(related='audit_info_id.matter_number', string="Matter Number")

    status = fields.Selection(selection=STATUS_SELECTION, default='ready', string='Fulfillment Status', tracking=True,
                              required=True)
    audit_workflow_status = fields.Selection(selection=AUDIT_WORKFLOW_STATUS_SELECTION, default='10_ready',
                                             tracking=True,
                                             required=True)
    audit_status = fields.Selection(selection=AUDIT_STATUS_SELECTION, tracking=True)
    audit_notes = fields.Text()
    state_status = fields.Selection(selection=ENTITY_UNIT_STATUSES, tracking=True, string="Audit State Status")
    # PS: This field is not being used right now. But adding it to prevent the JS validation for cancelled status.
    automation_status = fields.Selection(default='none', required=True,
                                         selection=[('none', 'Manual'),
                                                    ('waiting_for_automation', 'Ready'),
                                                    ('try_later', 'Try Later'),
                                                    ('in_progress', 'In Progress'),
                                                    ('error', 'Error'),
                                                    ('complete', 'Complete')],
                                         tracking=True)

    entity_unit_id = fields.Many2one('cgs.entity.unit', tracking=True, string="Audit Entity Name",
                                     compute='_compute_entity_unit', store=True)
    entity_id = fields.Many2one('cgs.entity', related="entity_unit_id.entity_id", tracking=True)

    audit_services = fields.Many2many(related='audit_info_id.audit_services', readonly=False)
    specialist_id = fields.Many2one('res.users', string='Assigned To',
                                    domain=lambda self: self.env['res.partner']._get_specialist_domain(),
                                    tracking=True,
                                    check_company=True)
    due_date = fields.Date()
    date_completed = fields.Date(store=True, compute='_compute_date_completed', readonly=True, string='Date Completed')
    ar_choice = fields.Boolean(compute='_compute_ar_choice', store=True, tracking=True)

    post_audit_order_line_id = fields.One2many('sale.order.line', 'audit_fulfillment_id', readonly=True, tracking=True)
    post_audit_order_id = fields.Many2one(related='post_audit_order_line_id.order_id', readonly=True, store=True,
                                          tracking=True)
    post_audit_lines_created = fields.Boolean(default=False)
    background_job_id = fields.Many2one('cgs.background.jobs')

    service_line_ids = fields.One2many('cgs.audit.service.line', 'audit_fulfillment_id', string="Services")
    recommended_service_line_ids = fields.One2many('cgs.audit.recommended.service.line', 'audit_fulfillment_id', string="Recommended Services")

    account_manager_reviewed = fields.Boolean(default=False, tracking=True)

    am_next_step_ids = fields.Many2many('cgs.audit.manager.next.steps', string="Manager Next Steps",
                                        compute='_compute_am_next_steps', store=True)

    am_next_steps_view = fields.Html(string="Manager Next Steps", compute="_compute_am_next_steps_view", sanitize=False)

    @api.depends('audit_info_id.audit_services')
    def _compute_ar_choice(self):
        ar = self.env.ref(PRODUCT_NAME_AR)
        for fulfillment in self:
            fulfillment.ar_choice = ar in fulfillment.audit_services

    @api.onchange('service_line_ids')
    def _onchange_service_line_selection(self):
        for record in self:
            selected_services = record.service_line_ids.filtered(lambda l: l.selected).mapped('service_id')
            record.audit_info_id.audit_services = [Command.set(selected_services.ids)]

    @api.onchange('entity_type')
    def _onchange_entity_type_selection(self):
        for record in self:
            updated_product = record.order_id._get_product(product_unique_id='cgs.product_template_audit',jurisdiction = record.jurisdiction_id, entity_type = record.entity_type)
            record.audit_info_id.order_line_id.product_id = updated_product.id

    @api.depends('audit_info_id.entity_name', 'order_line_id.product_id.name')
    def _compute_name(self):
        for fulfillment in self:
            fulfillment.name = f'{fulfillment.audit_info_id.entity_name} : {fulfillment.order_line_id.product_id.name}'

    def _compute_parent_account(self):
        for result in self:
            if result.account_id.parent_id:
                result.parent_account = result.account_id.parent_id.name
            else:
                result.parent_account = f'{result.account_id.company_id.name} (Business Unit)'

    @api.depends('audit_workflow_status')
    def _compute_date_completed(self):
        for record in self:
            if record.audit_workflow_status == '40_complete':
                record.date_completed = fields.Date.today()

    @api.onchange('audit_workflow_status')
    def _onchange_audit_workflow_status(self):
        for record in self:
            if record.audit_workflow_status == '10_ready':
                record.status = 'ready'
            elif record.audit_workflow_status in ['20_in_progress', '30_research']:
                if record.status not in ['ready_for_delivery', 'waiting_for_client']:
                    record.status = 'waiting_for_state'
            elif record.audit_workflow_status == '40_complete':
                if record.status != 'action_required':
                    record.status = 'complete'
            elif record.audit_workflow_status == '50_cancelled':
                record.status = 'cancelled'
            else:
                if not record.status:
                    record.status = 'waiting_for_state'

    def write(self, vals):
        if self.order_id.state == 'cancel' and not self.env.context.get("bypass_readonly_restriction"):
            raise ValidationError('This workflow task is associated with a cancelled order and cannot be modified.')
        if self.status == 'cancelled' and self.order_line_id and self.order_line_id.product_uom_qty == 0 and not self.env.context.get(
                "bypass_readonly_restriction"):
            raise ValidationError(
                'This workflow task is associated with a cancelled order line item and cannot be modified.')
        res = super(CgsFulfillmentAudit, self).write(vals)
        if vals.get('status') == 'cancelled':
            self._status_cancel()
        return res

    def _status_cancel(self):
        self.order_line_id.product_uom_qty = 0

    @api.onchange('status')
    def _onchange_fulfillment_status(self):
        for record in self:
            if record.status == 'ready':
                record.audit_workflow_status = '10_ready'
            elif record.status == 'cancelled':
                record.audit_workflow_status = '50_cancelled'
            elif record.status == 'waiting_for_client' or record.status == 'waiting_for_state' or record.status == 'ready_for_delivery':
                if record.audit_workflow_status != '30_research':
                    record.audit_workflow_status = '20_in_progress'
            elif record.status == 'complete' or record.status == 'action_required':
                record.audit_workflow_status = '40_complete'

    @api.depends('state_id', 'state_file_number', 'account_id', 'entity_unit_id.state_file_number')
    def _compute_entity_unit(self):
        for record in self:
            unit = None
            if record.state_file_number:
                unit = self.env['cgs.entity.unit'].search([
                    ('state_file_number', '=', record.state_file_number),
                    ('jurisdiction_id', '=', record.state_id.id),
                    ('account_id', '=', record.account_id.id),
                ], limit=1)
            # To handle cases where entity was selected from quote builder
            elif record.entity_unit_id and record.audit_info_id.entity_id:
                unit = record.entity_unit_id
            record.entity_unit_id = unit.id if unit else None

    def _update_empty_values_from_unit(self):
        vals = {}
        unit = self.entity_unit_id
        if not unit:
            return
        if not self.state_file_number and unit.state_file_number:
            vals["state_file_number"] = unit.state_file_number
        if not self.filing_date and unit.entity_id.date_of_formation:
            vals["filing_date"] = unit.entity_id.date_of_formation
        if not self.audit_forced_name and unit.forced_name:
            vals["audit_forced_name"] = unit.forced_name
        if not self.due_date and unit.next_filing_date:
            vals["due_date"] = unit.next_filing_date
        if not self.qualification_date and self.filing_type == 'foreign' and unit.registration_date:
            vals["qualification_date"] = unit.registration_date
        if vals:
            self.write(vals)

    @api.model
    def create(self, vals):
        fulfillment = super(CgsFulfillmentAudit, self).create(vals)
        # Find if record already exist in system under the same account based on entity selected in quote builder
        fulfillment._get_unit_based_on_entity_id_and_jurisdiction()
        # If the record already exist in the system populate the values if not already.
        fulfillment._update_empty_values_from_unit()
        # Generate audit fulfillment service lines
        fulfillment._generate_audit_fulfillment_service_lines(
            tag_xml_id='cgs.audit',
            target_field='service_line_ids',
            selected_from_field='audit_services'
        )
        # Generate audit fulfillment recommended service lines
        fulfillment._generate_audit_fulfillment_service_lines(
            tag_xml_id='cgs.audit_recommendations',
            target_field='recommended_service_line_ids',
            default_selected=False
        )
        return fulfillment

    def _get_unit_based_on_entity_id_and_jurisdiction(self):
        entity_id = self.audit_info_id.entity_id
        if entity_id:
            entity_unit_id = entity_id.unit_ids.filtered(lambda unit: unit.jurisdiction_id.id == self.state_id.id)[:1]
            self.entity_unit_id = entity_unit_id.id if entity_unit_id else None

    def _generate_audit_fulfillment_service_lines(self, tag_xml_id, target_field, selected_from_field=None, default_selected=False):
        # Generic method to generate service lines for a fulfillment record.
        tag = self.env.ref(tag_xml_id)
        services_to_add = self.env['product.template'].search([
            ('tag_ids', 'in', [tag.id])
        ])
        for fulfillment in self:
            existing_service_ids = fulfillment[target_field].mapped('service_id')
            service_lines = []
            for service in services_to_add - existing_service_ids:
                if selected_from_field:
                    selected = service in fulfillment[selected_from_field]
                else:
                    selected = default_selected
                service_lines.append(fields.Command.create({
                    'audit_fulfillment_id': fulfillment.id,
                    'service_id': service.id,
                    'selected': selected,
                    'quantity': 1
                }))
            fulfillment[target_field] = service_lines

    def action_open_entity_tab(self):
        self.ensure_one()
        if not self.entity_unit_id:
            return
        return self.entity_unit_id.action_open_entity_tab()

    def _get_cross_account_units(self, count=False):
        domain = [
            ('entity_id.name', '=', self.entity_name),
            ('entity_id.entity_type', '=', self.entity_type),
            ('company_id', '=', self.company_id.id),
            ('account_id', '!=', self.account_id.id),
            ('jurisdiction_id', '=', self.state_id.id),
        ]
        if count:
            return self.env['cgs.entity.unit'].search_count(domain)
        else:
            return self.env['cgs.entity.unit'].search(domain)

    def _add_next_step(self, next_step_ids, xml_id):
        next_step_id = self.env.ref(xml_id, False)
        if next_step_id and next_step_id.id not in next_step_ids:
            next_step_ids.append(next_step_id.id)
        return next_step_ids

    @api.depends('audit_services', 'audit_status', 'audit_notes', 'status', 'entity_name', 'entity_type', 'entity_unit_id')
    def _compute_am_next_steps(self):
        coa = self.env.ref(PRODUCT_NAME_CHANGE_OF_AGENT)
        ra = self.env.ref(PRODUCT_NAME_RA)
        for rec in self:
            next_step_ids = []
            if rec.status == 'action_required':
                next_step_ids = self._add_next_step(next_step_ids, 'cgs_audit.step_action_required')

            selected_service_ids = rec.audit_services
            if not selected_service_ids:
                if rec.audit_status in VALID_AUDIT_STATUSES:
                    next_step_ids = self._add_next_step(next_step_ids, 'cgs_audit.no_services_selected')
            else:
                if rec.audit_status in CONFIRM_SERVICE_STATUSES:
                    next_step_ids = self._add_next_step(next_step_ids, 'cgs_audit.confirm_services')

            if (rec.audit_status in ACTIVE_AUDIT_STATUSES
                    and coa in selected_service_ids
                    and ra not in selected_service_ids):
                next_step_ids = self._add_next_step(next_step_ids, 'cgs_audit.subscription_not_enrolled')

            if rec.audit_notes:
                next_step_ids = self._add_next_step(next_step_ids, 'cgs_audit.next_step_other')

            same_account_entity_count = self.env['cgs.entity'].search_count([
                ('name', '=', rec.entity_name),
                ('entity_type', '=', rec.entity_type),
                ('account_id', '=', rec.account_id.id),
            ])
            if rec.entity_unit_id or same_account_entity_count > 0:
                next_step_ids = self._add_next_step(next_step_ids, 'cgs_audit.entity_matched')
            if rec._get_cross_account_units(count=True):
                next_step_ids = self._add_next_step(next_step_ids, 'cgs_audit.entity_matched_cross_account')

            rec.am_next_step_ids = [Command.set(next_step_ids)]

    def _compute_am_next_steps_view(self):
        for record in self:
            bullets = "".join(f"<li>{step.description}</li>" for step in record.am_next_step_ids)
            record.am_next_steps_view = f"<ul>{bullets}</ul>" if bullets else ""

    def _get_entity(self):
        entity_id = self.entity_id or self.env['cgs.entity'].search([
            ('name', '=', self.entity_name),
            ('entity_type', '=', self.entity_type),
            ('company_id', '=', self.company_id.id),
            ('account_id', '=', self.account_id.id),
        ], limit=1)
        return entity_id

    def _get_entity_unit(self, entity_id):
        unit_id = self.entity_unit_id
        if not unit_id and entity_id:
            unit_id = entity_id.unit_ids.filtered(lambda unit: unit.jurisdiction_id.id == self.state_id.id)[:1]
        return unit_id

    def _check_entity_mismatch(self, entity_id, update=False):
        if not entity_id:
            return False
        # self.entity_id is computed using SFN, there is a chance that name might not match
        mismatch = entity_id.name != self.entity_name or entity_id.entity_type != self.entity_type
        if mismatch and update:
            entity_id.write({'name': self.entity_name, 'entity_type': self.entity_type})
            return False
        return mismatch

    def _check_entity_unit_mismatch(self, unit_id, update=False):
        if not unit_id:
            return False
        registration_date = self.filing_date if self.filing_type == 'domestic' else self.qualification_date
        mismatch = (not safe_equal(unit_id.filing_type, self.filing_type)
                    or not safe_equal(unit_id.registration_date, registration_date)
                    or not safe_equal(unit_id.state_file_number, self.state_file_number)
                    or not safe_equal(unit_id.forced_name, self.audit_forced_name))
        if mismatch and update:
            unit_id.write({
                'filing_type': self.filing_type,
                'registration_date': registration_date,
                'forced_name': self.audit_forced_name,
                'state_file_number': self.state_file_number,
            })
            return False
        return mismatch

    def action_review_audit(self):
        self.ensure_one()
        entity_id = self._get_entity()
        unit_id = self._get_entity_unit(entity_id)
        if self.audit_status in VALID_AUDIT_STATUSES:
            if (self._get_cross_account_units(count=True)
                    or self._check_entity_mismatch(entity_id)
                    or self._check_entity_unit_mismatch(unit_id)):
                return {
                    'view_mode': 'form',
                    'view_id': self.env.ref('cgs_audit.cgs_audit_fulfillment_review_wizard_view').id,
                    'res_model': 'cgs.audit.fulfillment.review.wizard',
                    'type': 'ir.actions.act_window',
                    'target': 'new',
                    'context': {
                        'default_fulfillment_id': self.id,
                    },
                    'name': 'Entity Match Found'
                }
        self.write({
            'account_manager_reviewed': True
        })

    def _create_post_audit_entity(self):
        return self.env['cgs.entity'].create({
                'account_id': self.account_id.id,
                'name': self.entity_name,
                'entity_type': self.entity_type,
                'status': 'pending'
            })

    def _create_post_audit_entity_unit(self, entity_id):
        return self.env['cgs.entity.unit'].create({
            'forced_name': self.audit_forced_name,
            'entity_id': entity_id.id,
            'jurisdiction_id': self.state_id.id,
            'state_file_number': self.state_file_number,
            'registration_date': self.filing_date if self.filing_type == 'domestic' else self.qualification_date,
            'filing_type': self.filing_type,
            'next_filing_date': self.due_date,
            'status': 'pending'
        })

    def find_or_create_unit(self):
        entity_id = self._get_entity()
        unit_id = self._get_entity_unit(entity_id)
        if not entity_id:
            entity_id = self._create_post_audit_entity()
        if not unit_id:
            unit_id = self._create_post_audit_entity_unit(entity_id)
        self.write({
            'entity_unit_id': unit_id.id
        })

    def create_post_audit_quote(self, project_id):
        quote = self.env['sale.order'].create({
            'company_id': self.company_id.id,
            'partner_id': self.order_id.partner_id.id,
            'ordered_for_id': self.order_id.ordered_for_id.id,
            'partner_invoice_ids': self.order_id.partner_invoice_ids.ids,
            'partner_shipping_ids': self.order_id.partner_shipping_ids.ids,
            'partner_shipping_cc_ids': self.order_id.partner_shipping_cc_ids.ids,
            'entity_id': self.entity_id.id,
            'order_line': [],
            'order_priority': self.order_id.order_priority,
            'project_id': project_id.id,
            'matter_number': self.matter_number
        })
        lines = []
        product_tmpl_ids = []
        for service in self.recommended_service_line_ids:
            if service.selected:
                line = self._create_quote_line(quote, service)
                if line:
                    lines.append(line.id)
                    product_tmpl_ids.append(service.service_id.id)

        for service in self.service_line_ids:
            if service.selected and service.service_id.id not in product_tmpl_ids:
                line = self._create_quote_line(quote, service)
                if line:
                    lines.append(line.id)
        self.write({
            'post_audit_order_line_id': [Command.link(lid) for lid in lines],
            'post_audit_lines_created': True
        })

    def _create_quote_line(self, quote, service):
        try:
            filing_speed_name = 'Routine' if not service.service_id._is_ra() else None
            default = None if not service.service_id._is_ar() else {'due_date': self.due_date}
            line = quote.with_company(quote.company_id.id)._create_order_line(
                product_name=service.service_id.name,
                entity=self.entity_id,
                jurisdiction=self.jurisdiction_id,
                filing_speed_name=filing_speed_name,
                entity_type=self.entity_type,
                quantity=service.quantity,
                default=default,
            )
            return line
        except Exception as e:
            _logger.exception(f'Post Audit order line creation error: {e}')
            quote.message_post(body=f"Post Audit order creation error: Unable to add line item for {service.service_id.name}")
            return None
