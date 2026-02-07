from odoo import models, fields, api
from odoo.addons.cgs_fulfillment.const import CARRIERS, METHOD_OF_FILING
from odoo.addons.cgs.const import PRODUCTS_WITH_OWNERSHIP
from odoo.addons.cgs_partner_integration.const import WAITING_FOR_STATE, TRY_LATER, WAITING_FOR_CLIENT
import logging
from odoo.exceptions import ValidationError
import re
import base64
from datetime import timedelta, date
import holidays

_logger = logging.getLogger(__name__)

STATUS_SELECTION = [
    #  the commented statuses below are not needed for first release but will likely be needed later
    # ('waiting_for_audit', 'Waiting for Audit'),
    # ('waiting_for_am', 'Waiting for AM'),
    ('ready', 'Ready'),
    ('action_required', 'Action Required'),
    ('waiting_for_client', 'Waiting for Client'),
    # ('client_pause', 'Client Pause'),
    ('cancelled', 'Cancelled'),
    # ('in_progress', 'In Progress'),
    ('waiting_for_state', 'Waiting for State'),
    ('ready_for_delivery', 'Ready for Delivery'),
    ('complete', 'Complete')]


class CgsFulfillmentWorkflow(models.Model):
    '''The CGS Fulfillment Workflow model is intended to follow these design goals and assertions about
        odoo's ORM and view framework.

            1. The product must support multiple fulfillment types which contain specific fields depending on the
                related service

            2. There will also be fields and methods that are common to all fulfillment types (e.g. status,
                order_line, etc.) It is important to avoid duplicate data storage and business logic
                within methods across the various fulfillment types

            3. Rather than managing all the data and business logic associated with fulfillment subtypes in a single
                model, it is important to have unique models to avoid one large model with all these definitions, since
                that would be brittle and difficult to update without potentially breaking existing functionality
                as new fulfillment types are added to the system

            4. The product must display an aggregate of all fulfillment tasks in a single tree view rather than
                requiring a user to navigate to individual tree views for each fulfillment type

            5. A tree view cannot be backed by an abstract model
                https://www.odoo.com/forum/help-1/from-tree-view-to-dynamic-form-view-100959

            6. A tree view cannot be backed by multiple models directly without having a parent model coordinate the
                common/related fields
                https://www.odoo.com/forum/help-1/how-to-show-data-from-different-model-to-single-tree-view-141533

            7. A parent model cannot have a direct one2many relationship with an abstract model as the orm framework
                does not know what table to join to retrieve the child data.  The one2manyReference field type must be
                used to allow multiple child models that descend from the same abstract model to be associated with
                the parent model

            8. Fulfillment model subtypes cannot inherit directly from the parent model.  This is the case
                because all the field definitions and database storage would be duplicated in the sub type tables,
                which could lead to data discrepancies between the parent fulfillment record and the child fulfillment
                record.  It is better to use odoo's related field mechanism to avoid duplicating this data.  To avoid
                creating multiple related field definitions for fields and methods that are common to all
                fulfillment types, we do this once in an abstract model called CgsFulfillmentBase

            9. It would also be possible to create a database view that aggregates the various fulfillment model
                definitions and display that in a tree view using the method linked below, however that appears to
                be overly complex in terms of maintaining custom data access code rather than relying more heavily
                on odoo's orm provided data access using the patterns described above
                https://divyansht40.medium.com/odoo-fetch-and-merge-data-from-multiple-tables-c5a1050cc0e0
    '''

    _name = 'cgs.fulfillment.workflow'
    _description = 'Fulfillment workflow'
    _order = 'create_date desc'
    _check_company_auto = True

    name = fields.Char(compute='_compute_name', store=True, tracking=True)
    is_ownership_visible = fields.Boolean(default=False, compute='_compute_ownership_visibility')
    entity_id = fields.Many2one('cgs.entity', related='order_id.entity_id', store=True, string='Entity', readonly=True,
                                tracking=True)
    entity_previous_name = fields.Char(related='entity_id.previous_name')
    company_id = fields.Many2one(related='order_id.company_id', string='Company', store=True, readonly=True)
    notes = fields.Text(related='entity_id.notes')
    account_id = fields.Many2one('res.partner', related='entity_id.account_id', string='Account', store=True,
                                 readonly=True, tracking=True)

    parent_account = fields.Char(compute='_compute_parent_account')

    governance_ids = fields.One2many(related='order_id.governance_ids', readonly=False)
    filing_info_id = fields.One2many(related='order_id.filing_info_id', readonly=False)
    disbursement_ids = fields.One2many('cgs.fulfillment.disbursement', 'fulfillment_workflow_id', readonly=False, tracking=True)

    order_line_id = fields.Many2one('sale.order.line', string='Order line', tracking=True)
    quantity = fields.Float(related='order_line_id.product_uom_qty')
    order_id = fields.Many2one('sale.order', related='order_line_id.order_id', store=True, string='Order',
                               readonly=True,
                               tracking=True)
    item_number = fields.Char(related='order_line_id.item_number')
    implied_ar_pre_payment_required = fields.Many2one(related='account_id.implied_ar_pre_payment_required', string='Prepayment Required')

    account_manager_id = fields.Many2one('res.users', related='order_id.user_id', store=True, string='Account Manager')

    product_template_id = fields.Many2one(related='order_line_id.product_template_id', store=True, string='Service')
    jurisdiction_ptav_id = fields.Many2one('product.template.attribute.value', related='order_line_id.jurisdiction_id',
                                           string="Jurisdiction", store=True, tracking=True)
    sub_jurisdiction_ptav_id = fields.Many2one(related='order_line_id.sub_jurisdiction_id', store=True)
    jurisdiction_type_ptav_id = fields.Many2one(related='order_line_id.jurisdiction_type_id', store=True)
    filing_speed_id = fields.Many2one('product.template.attribute.value', related='order_line_id.filing_speed_id',
                                      string="Filing Speed id", tracking=True, store=True)

    filing_speed_name = fields.Char(string='Filing Speed',
                                    related='filing_speed_id.product_attribute_value_id.name', store=True)
    jurisdiction_name = fields.Char(string='Jurisdiction',
                                    related='jurisdiction_ptav_id.name', store=True)

    evidence_ids = fields.One2many('cgs.entity.evidence', 'fulfillment_workflow_id', tracking=True)
    first_evidence_attachment_name = fields.Char(compute='_compute_first_evidence', store=False)
    first_evidence_attachment_file = fields.Binary(compute='_compute_first_evidence', string="Evidence", store=False,
                                                   attachment=True)

    entity_unit_id = fields.Many2one('cgs.entity.unit', tracking=True)
    forced_name = fields.Char(related='entity_unit_id.forced_name')

    foreign_unit_id = fields.Many2one('cgs.entity.unit', compute='_compute_foreign_unit_id', store=True)

    status = fields.Selection(selection=STATUS_SELECTION, default='ready', string='Fulfillment Status', tracking=True,
                              required=True)
    status_updated_timestamp = fields.Datetime(string='Fulfillment Status Updated Timestamp',
                                               default=lambda self: fields.Datetime.now())
    date_sent_to_state = fields.Datetime(readonly=True)
    date_sent_to_client = fields.Datetime(readonly=True)
    date_filed = fields.Datetime(readonly=False)

    automation_status = fields.Selection(default='none',
                                         selection=[('none', 'Manual'),
                                                    ('waiting_for_automation', 'Ready'),
                                                    ('try_later', 'Try Later'),
                                                    ('in_progress', 'In Progress'),
                                                    ('error', 'Error'),
                                                    ('complete', 'Complete')],
                                         tracking=True)

    specialist_id = fields.Many2one('res.users', string='Assigned To',
                                    domain=lambda self: self._get_specialist_domain(),
                                    tracking=True,
                                    check_company=True)

    automation_status_timestamp = fields.Datetime()
    automation_exception_message = fields.Char(string='Automation exception message')
    automation_exception_code = fields.Char(string='Automation exception code')
    automation_exception_code_text = fields.Char(string='Automation exception code text')

    fulfillment_exceptions = fields.One2many('cgs.sale.order.fulfillment.exception.rel', 'workflow_id',
                                             string='Fulfillment Exceptions', stored=True)

    exception_reason_id = fields.Many2one('cgs.fulfillment.exception.reason',
        compute='_compute_last_unresolved_exceptions', string="Exception Reason", readonly=1, store=True
    )

    is_submitted_for_automation = fields.Boolean(default=False)
    resubmit_log_ids = fields.One2many('cgs.fulfillment.workflow.resubmit.logs', 'fulfillment_id',
                                       string='Resubmissions')
    total_resubmit_count = fields.Integer(compute='_compute_resubmit_count', string='Resubmit Count', store=True)
    order_priority = fields.Selection(related='order_id.order_priority', store=True)
    priority_by_due_date = fields.Selection(
        [('1', ''), ('2', ''), ('3', '')],
        compute="_compute_priority",
        store=False,
    )
    payment_status = fields.Selection(related='order_id.payment_status', store=True)

    filer_needed = fields.Boolean(compute='_compute_filer_needed')

    filer_id = fields.Many2one('res.users', tracking=True, check_company=True, domain="[('company_ids', 'in', company_id)]")
    dba_id = fields.Many2one(related='order_line_id.dba_id')

    @api.depends("due_date")
    def _compute_priority(self):
        today = fields.Date.today()
        for record in self:
            if record.due_date:
                if record.due_date < today:
                    record.priority_by_due_date = '1'  # Overdue (Red)
                elif record.due_date < record._calculate_end_date_from_business_days(today, 11): #due date within 0-10 days
                    record.priority_by_due_date = '2'  # Due soon (Yellow)
                else:
                    record.priority_by_due_date = '3'  # On time (Green)
            else:
                record.priority_by_due_date = False

    confirmation_number = fields.Char(tracking=True)
    method_of_filing = fields.Selection(
        selection=METHOD_OF_FILING,
        tracking=True
    )

    @api.depends('fulfillment_exceptions', 'fulfillment_exceptions.resolved_date')
    def _compute_last_unresolved_exceptions(self):
        for record in self:
            record.exception_reason_id = None
            for exception in record.fulfillment_exceptions[::-1]:
                if not exception.resolved_date:
                    record.exception_reason_id = exception.reason_id.id
                    break

    @api.depends('entity_unit_id.filing_type')
    def _compute_foreign_unit_id(self):
        # Adding api.depends here as the filing_type is not set when entity unit is created
        for record in self:
            record.foreign_unit_id = False
            if record.entity_unit_id.filing_type == 'foreign':
                record.foreign_unit_id = record.entity_unit_id.id

    failed_entity_name = fields.Char(related='entity_id.failed_entity_name')

    disbursement_ids = fields.One2many('cgs.fulfillment.disbursement', 'fulfillment_workflow_id', readonly=False, tracking=True)

    date_expected = fields.Date(string='Expected by', compute="compute_date_expected", readonly=False, tracking=True, store='True')

    is_exception_resolved = fields.Boolean(default=True)

    cid = fields.Char(related='entity_unit_id.cid', readonly=False)

    pin = fields.Char(related='entity_unit_id.pin', readonly=False)


    ucc_regarding_description = fields.Char(string='Search Term', related='order_line_id.search_term_id.name', store='True', readonly=False)
    ucc_regarding_reference = fields.Char(string='Search Reference', related='order_line_id.search_term_id.search_term_info_id.name', store='True', readonly=False)
    ucc_regarding_result = fields.Char(string='Search Result', related='order_line_id.search_term_id.search_term_info_id.ucc_regarding_result', readonly=False, store='True')
    supported_vendor_ids = fields.One2many('res.partner', compute='_compute_supported_vendor_ids')
    vendor = fields.Many2one('res.partner', domain="[('id', 'in', supported_vendor_ids)]", readonly=False, tracking=True)
    ucc_regarding_from_date = fields.Date(string='From Date', related='order_line_id.search_term_id.search_term_info_id.ucc_regarding_from_date', readonly=False)
    ucc_regarding_through_date = fields.Date(string='Through Date', related='order_line_id.search_term_id.search_term_info_id.ucc_regarding_through_date', readonly=False)
    copies = fields.Selection(related='order_line_id.search_term_id.search_term_info_id.copies', readonly=False)
    timeframe = fields.Selection(related='order_line_id.search_term_id.search_term_info_id.timeframe', readonly=False)
    vendor_emailed = fields.Datetime()
    is_ribbon = fields.Boolean(default=False)

    tracking_number = fields.Char(tracking=True)
    carrier_service = fields.Selection(
        selection=CARRIERS,
        string='Carrier Service',
        tracking=True
    )

    fulfillment_priority_score = fields.Integer(
        string="Priority Score",
        compute="_compute_fulfillment_priority_score",
        store=True,
        group_operator=None
    )

    fulfillment_priority_tooltip = fields.Char(compute='_compute_fulfillment_priority_tooltip', store=True)



    @api.depends('date_expected', 'order_priority')
    def _compute_fulfillment_priority_tooltip(self):
        today = fields.Date.today()
        for rec in self:
            if rec.status == 'cancelled':
                continue
            fulfillment_priority_tooltip = ''
            if rec.order_priority == '10':
                fulfillment_priority_tooltip = 'Order Priority is Urgent'
            elif rec.date_expected:
                days = (rec.date_expected - today).days
                if days < 0:
                    fulfillment_priority_tooltip = f"Expected Due Date is Past Due by {abs(days)} days"
                elif days < 5:
                    fulfillment_priority_tooltip = f"Expected Due Date is Less than {abs(days)} days"
            if not fulfillment_priority_tooltip:
                if rec.order_priority == '20':
                    fulfillment_priority_tooltip = 'Order Priority is High'
                elif rec.order_priority == '30':
                    fulfillment_priority_tooltip = 'Order Priority is Medium'
                else:
                    fulfillment_priority_tooltip = 'Order Priority is Low'
            rec.fulfillment_priority_tooltip = fulfillment_priority_tooltip

    @api.depends("order_priority", "date_expected", "status_updated_timestamp", "create_date")
    def _compute_fulfillment_priority_score(self):
        today = date.today()

        for record in self:
            if record.status == 'cancelled':
                continue
            score = 0

            # 1. Order Priority (most important, lower = higher priority)
            order_map = {'10': 0, '20': 1, '30': 2, '40': 3}
            score += order_map.get(record.order_priority, 3) * 1000  # 0, 100, or 200

            # 2. Expected Date (closer = higher priority)
            if record.date_expected:
                days_left = (record.date_expected - today).days
                if days_left <= 2:
                    score += 100
                elif days_left <= 4:
                    score += 200
                else:
                    score += 300
            else:
                score += 300

            # 3. Last Status Update (older = higher priority)
            if record.status_updated_timestamp:
                days_since_status = (today - record.status_updated_timestamp.date()).days
                if days_since_status >= 5:
                    score += 10
                elif days_since_status >= 3:
                    score += 20
                else:
                    score += 30
            else:
                score += 30

            # 4. Create Date (older = higher priority)
            if record.create_date:
                days_since_created = (today - record.create_date.date()).days
                if days_since_created >= 5:
                    score += 1
                elif days_since_created >= 3:
                    score += 2
                else:
                    score += 3
            else:
                score += 3
            record.fulfillment_priority_score = score

    def _compute_supported_vendor_ids(self):
        for item in self:
            product_id = item.order_line_id.product_id
            vendors = self.env['product.supplierinfo'].search([
                ('name.cgs_type', '=', 'vendor'),
                ('name.company_id', 'in', [item.company_id.id, False]),
                ('product_id', '=', product_id.id)
            ]).name
            item.supported_vendor_ids = [(6, 0, vendors.ids)]

    def action_tab(self):
        subtask = self._get_subtask()
        menu_id = self.env.context.get('menu_id', 'cgs_fulfillment.fulfillment_menu_root')
        menu_id = self.env.ref(menu_id, raise_if_not_found=False)
        menu_query = ''
        if menu_id:
            menu_query = f'menu_id={menu_id.id}&'
        return {
            'type': 'ir.actions.act_url',
            'target': 'new',
            'url': f'/web#{menu_query}id={subtask.id}&model={subtask._name}&view_type=form'
        }

    def _get_specialist_domain(self):
        fulfillment_group = self.env.ref("cgs_fulfillment.cgs_fulfillment")
        return f"""[
            ('groups_id', 'in', {fulfillment_group.ids}),
            ('company_ids', 'in', [company_id])
        ]"""

    no_evidence_reason = fields.Selection(string="Reason If Evidence Not Attached",
                                          selection=[('not_provided', 'Evidence not provided by jurisdiction'),
                                                     ('attached_to_related',
                                                      'Evidence attached to related service line')])

    subscription_start_date = fields.Date(related='order_line_id.subscription_start_date')
    subscription_end_date = fields.Date(related='order_line_id.subscription_end_date')
    due_date = fields.Date(related='order_line_id.due_date', readonly=False, store=True)

    subtask_model = fields.Char(copy=False)
    subtask_id = fields.Many2oneReference(model_field='subtask_model', readonly=True, copy=False)

    coa_filing_date = fields.Date(string='COA Filing Date')

    action_required_reason_id = fields.Many2one('cgs.fulfillment.action.required.reason', tracking=True)

    order_legacy_id = fields.Char(related='order_id.legacy_id', string='Order Legacy ID')
    account_legacy_id = fields.Char(related='account_id.legacy_id', string='Account Legacy ID')
    client_order_ref = fields.Char(related='order_id.client_order_ref')

    def _compute_parent_account(self):
        for result in self:
            if result.account_id.parent_id:
                result.parent_account = result.account_id.parent_id.name
            else:
                result.parent_account = f'{result.account_id.company_id.name} (Business Unit)'

    def _is_in_progress(self):
        return self.status not in ['ready', 'waiting_for_client']

    def _is_fulfilled(self):
        return self.status and self.status in ['ready_for_delivery', 'complete']

    def _get_subtask(self):
        return self.env[self.subtask_model].browse(self.subtask_id)

    def _validate_pattern(self, pattern, value):
        if re.match(pattern, value):
            return True
        return False

    def write(self, vals):
        # The goal of this update invoke the subtasks mail thread handling
        # which will log the appropriate fields the related fields that
        # were updated on the parent model

        if not self.env.context.get("bypass_update_subtask"):
            self.update_subtask()

        if "status" in vals:
            automation_status = vals.get('automation_status', None)
            self.update_status_date_change(vals["status"], automation_status)
            if vals['status'] and not vals.get("is_ribbon"):
                vals['is_ribbon'] = False
            # if status is changing to any other status than waiting for client, then consider the exceptions resolved
            if vals['status'] != 'waiting_for_client' and 'waiting_for_client' in self.mapped('status'):
                unresolved_exceptions = self.fulfillment_exceptions.filtered_domain([
                    ('workflow_id.status', '=', 'waiting_for_client'),
                    ('is_resolved', '=', False)
                ])
                if unresolved_exceptions:
                    unresolved_exceptions.action_resolve_exception()

            if vals['status'] != 'action_required':
                vals['action_required_reason_id'] = False
        res = super().write(vals)

        return res

    def update_subtask(self):
        for record in self:
            subtask = record._get_subtask()
            if subtask:
                subtask.with_context(bypass_readonly_restriction=True).update({'write_date': fields.Datetime.now()})

    def update_status_date_change(self, new_status, new_automation_status=None):
        now = fields.Datetime.now()
        for record in self:
            # Only update timestamp if new status value is different from the original value
            if record.status != new_status:
                record.status_updated_timestamp = now
                if new_status == WAITING_FOR_STATE and new_automation_status != TRY_LATER:
                    record.date_sent_to_state = now
                if new_status == WAITING_FOR_CLIENT:
                    record.date_sent_to_client = now


    def _add_evidence(self, evidence):
        subtask = self._get_subtask()
        subtask.write({'evidence_ids': [(4, evidence.id)]})


    @api.depends('entity_id.name')
    def _compute_name(self):
        for fulfillment in self:
            if fulfillment.order_line_id.product_template_id.fulfillment_model == 'cgs.fulfillment.ucc':
                fulfillment.name = fulfillment.order_line_id.product_id.name
            else:
                fulfillment.name = f'{fulfillment.entity_id.name} : {fulfillment.order_line_id.product_id.name}'

    @api.depends('product_template_id.name')
    def _compute_ownership_visibility(self):
        for fulfillment in self:
            fulfillment.is_ownership_visible = False
            if fulfillment.product_template_id.name in PRODUCTS_WITH_OWNERSHIP:
                fulfillment.is_ownership_visible = True
                break

    @api.depends('evidence_ids.attachment_ids.name', 'evidence_ids.attachment_ids.datas')
    def _compute_first_evidence(self):
        for fulfillment in self:
            attachment = fulfillment.evidence_ids.attachment_ids[:1]
            fulfillment.first_evidence_attachment_name = attachment.name
            fulfillment.first_evidence_attachment_file = attachment.datas


    def send_notification_to_partner(self, event):
        fulfillment = self
        fulfillment_unit = self._get_subtask()
        order = fulfillment.order_id
        request_data = order._get_order(event)
        line_details = request_data['details']
        request_data = fulfillment_unit._get_order_data(fulfillment, request_data)
        request_data['details'] = line_details
        order._send_to_event_bridge(request_data)

    def _build_json(self, request_data):
        request_data['data']['galaxy']['orderLineDetails'][0] = {
                "orderLineId": self.item_number,
                "jurisdiction": self.jurisdiction_ptav_id.name,
                "serviceName": self.product_template_id.name,
                "status": self.automation_status,
                "exceptionMessage": "",
                "exceptionCode": "",
                # "evidenceUrl": self.evidence_ids
        }
        request_data['data']['galaxy']['productType'] = self.product_template_id.name
        request_data['data']['galaxy']['entity']['hireWithinTwelveMonths'] = self.filing_info_id.hire_within_twelve_months
        request_data['data']['galaxy']['entity']['vehicle55kPounds'] = self.filing_info_id.vehicle_55k_Pounds
        request_data['data']['galaxy']['entity']['gambling'] = self.filing_info_id.gambling
        request_data['data']['galaxy']['entity']['veteranOwned'] = self.filing_info_id.veteran_owned
        request_data['data']['galaxy']['entity']['alcoholTobaccoFirearm'] = self.filing_info_id.alcohol_tobacco_firearm
        request_data['data']['galaxy']['entity']['highestEmployeeCountNextTwelveMonths'] = self.filing_info_id.highest_employee_count_next_twelve_months
        request_data['data']['galaxy']['entity']['membersCount'] = self.filing_info_id.llc_members
        request_data['data']['galaxy']['entity']['membersMarried'] = self.filing_info_id.members_married
        request_data['data']['galaxy']['entity']['alternativeName'] = self.filing_info_id.alternative_name

        request_data['serviceType'] = self.product_template_id.name
        request_data['sourceFulfillmentId'] = self.id
        request_data['sourceOrderId'] = str(self.order_id.id)
        return request_data

    def _get_order_line_data(self):
        evidences = self.evidence_ids
        s3_path = ''
        ein = ''
        state_file_number = ''
        filing_type = self.entity_unit_id.filing_type or ''
        evidence_path = []
        if self.entity_id.fein:
            ein = self.entity_id.fein

        fulfillment_unit = self._get_subtask()
        if fulfillment_unit.document_number:
            state_file_number = fulfillment_unit.document_number

        for evidence in evidences:
            if evidence.attachment_ids:
                s3_path = evidence.attachment_ids[-1].s3_path
                evidence_path.append(evidence.attachment_ids.s3_path)

        exception_code = ''
        exception_message = ''
        exception_reason = ''
        exception = len(self.fulfillment_exceptions) and self.fulfillment_exceptions[::-1][0]
        if exception and not exception.resolved_date:
            exception_message = exception.description if exception.description else ''
            if exception.reason_id:
                exception_code = exception.reason_id.code
                exception_reason = exception.reason_id.name

        filing_date = ''
        if fulfillment_unit.filing_date:
            filing_date = fulfillment_unit.filing_date.strftime('%m/%d/%Y')
        item = {
            "orderLineId": self.item_number,
            "fulfillmentId": self.id,
            "unitId": self.entity_unit_id.id if self.entity_unit_id else None,
            "jurisdiction": self.entity_unit_id.jurisdiction_id.code if self.entity_unit_id else None,
            "serviceName": self.product_template_id.name,
            "status": self.automation_status,
            "exceptionCode": exception_code,
            "exceptionReason": exception_reason,
            "exceptionMessage": exception_message,
            "evidenceUrl": '',
            "evidenceS3Path": s3_path,
            "ein": ein,
            "fileNumber": state_file_number,
            "orderStatus": self.status,
            "filingDate": filing_date,
            "evidencePath": evidence_path,
            "serviceLevel": self.filing_speed_id.name if self.filing_speed_id else "",
            "assignedTo": self.specialist_id.name if self.specialist_id else "",
            "ppoBusinessAddress": [],
            # Pass external ID as 'cgs.<unique-xml-id>'
            "externalID": self.product_template_id.get_external_id().get(self.product_template_id.id),
            "baseCost": fulfillment_unit.base_cost,
            "filingType": filing_type.upper()
        }

        if self.entity_unit_id:
            item["effectiveDate"] = self.entity_unit_id.effective_date.strftime(
                '%Y-%m-%d') if self.entity_unit_id.effective_date else None
            unit = self.entity_unit_id
            if unit.principal_address:
                principal_address = unit.principal_address._get_partner_json(is_ppo_address=True)
                principal_address['type'] = "PRINCIPAL"
                item['ppoBusinessAddress'].append(principal_address)

            if unit.mailing_address:
                mailing_address = unit.mailing_address._get_partner_json(is_ppo_address=True)
                mailing_address['type'] = "MAILING"
                item['ppoBusinessAddress'].append(mailing_address)

            if unit.prior_registered_agent_name:
                prior_registered_agent_name = unit.prior_registered_agent_name
                item['priorRegisteredAgentName'] = prior_registered_agent_name

            if unit.prior_registered_agent_address:
                prior_registered_agent_address = unit.prior_registered_agent_address._get_partner_json(
                    is_ppo_address=True)
                item['priorRegisteredAgentAddress'] = prior_registered_agent_address

            if unit.ra_id:
                item['agent'] = unit.ra_id._get_partner_json()

            if unit.forced_name:
                item['forcedName'] = unit.forced_name

            if fulfillment_unit.subscription_start_date:
                item['subscriptionStartDate'] = fulfillment_unit.subscription_start_date.strftime('%m/%d/%Y')

            if fulfillment_unit.subscription_end_date:
                item['subscriptionEndDate'] = fulfillment_unit.subscription_end_date.strftime('%m/%d/%Y')

        return item

    def _remove_exception_message(self):
        self.update({
            'automation_exception_message': '',
            'automation_exception_code_text': '',
            'automation_exception_code': ''
        })

    def _formation_validation(self):
        fulfillment = self
        workflow_missing_mandatory_data = set()
        subtask = fulfillment._get_subtask()
        if not subtask.document_number:
            workflow_missing_mandatory_data.add(fulfillment.item_number)
        if not subtask.filing_date:
            workflow_missing_mandatory_data.add(fulfillment.item_number)
        if not subtask.no_evidence_reason and not self.evidence_ids:
            workflow_missing_mandatory_data.add(fulfillment.item_number)
        if not subtask.filing_type:
            workflow_missing_mandatory_data.add(fulfillment.item_number)

        return workflow_missing_mandatory_data

    def _ein_validation(self):
        fulfillment = self
        subtask = fulfillment._get_subtask()
        workflow_missing_mandatory_data = set()
        if not subtask.fein:
            workflow_missing_mandatory_data.add(fulfillment.item_number)
        elif subtask.fein:
            if not self._validate_pattern(pattern=r'^\d{2}-\d{7}$', value=subtask.fein):
                workflow_missing_mandatory_data.add(fulfillment.item_number)
        if not subtask.no_evidence_reason and not self.evidence_ids:
            workflow_missing_mandatory_data.add(fulfillment.item_number)
        if not subtask.filing_type:
            workflow_missing_mandatory_data.add(fulfillment.item_number)

        return workflow_missing_mandatory_data

    def _coa_validation(self):
        fulfillment = self
        workflow_missing_mandatory_data = set()
        subtask = fulfillment._get_subtask()
        if not subtask.document_number:
            workflow_missing_mandatory_data.add(fulfillment.item_number)
        if not subtask.filing_date:
            workflow_missing_mandatory_data.add(fulfillment.item_number)
        if not subtask.no_evidence_reason and not self.evidence_ids:
            workflow_missing_mandatory_data.add(fulfillment.item_number)
        if not subtask.filing_type:
            workflow_missing_mandatory_data.add(fulfillment.item_number)
        if not subtask.coa_filing_date:
            workflow_missing_mandatory_data.add(fulfillment.item_number)

        return workflow_missing_mandatory_data

    def _ir_validation(self):
        fulfillment = self
        workflow_missing_mandatory_data = set()
        subtask = fulfillment._get_subtask()
        if not subtask.document_number:
            workflow_missing_mandatory_data.add(fulfillment.item_number)
        if not subtask.filing_date:
            workflow_missing_mandatory_data.add(fulfillment.item_number)
        if not subtask.no_evidence_reason and not self.evidence_ids:
            workflow_missing_mandatory_data.add(fulfillment.item_number)
        if not subtask.filing_type:
            workflow_missing_mandatory_data.add(fulfillment.item_number)

        return workflow_missing_mandatory_data

    def _scorp_validation(self):
        fulfillment = self
        subtask = fulfillment._get_subtask()
        workflow_missing_mandatory_data = set()
        if not subtask.no_evidence_reason and not self.evidence_ids:
            workflow_missing_mandatory_data.add(fulfillment.item_number)
        if not subtask.filing_type:
            workflow_missing_mandatory_data.add(fulfillment.item_number)

        return workflow_missing_mandatory_data

    def _change_entity_status(self):

        set_active = True
        unit_ids = self.order_id.order_line.fulfillment_workflow_id.entity_unit_id

        for line in self.order_id.order_line:
            if line.fulfillment_status is False:
                continue

            if (line.product_template_id.is_formation() or line.product_template_id._is_coa() or line.product_template_id.is_qualification()) and line.fulfillment_status not in ['ready_for_delivery', 'complete']:
                set_active = False
                unit_ids -= line.fulfillment_workflow_id.entity_unit_id

        if self.entity_id._is_pending() and (unit_ids or set_active):
            self.entity_id._set_active()

        for unit in unit_ids:
            if unit._is_pending():
                unit._set_active()


    def _ar_subscription_validation(self):
        fulfillment = self
        subtask = fulfillment._get_subtask()
        workflow_missing_mandatory_data = set()
        if not subtask.document_number:
            workflow_missing_mandatory_data.add(fulfillment.item_number)
        if not subtask.filing_date:
            workflow_missing_mandatory_data.add(fulfillment.item_number)
        if not subtask.filing_type:
            workflow_missing_mandatory_data.add(fulfillment.item_number)
        if not subtask.no_evidence_reason and not self.evidence_ids:
            workflow_missing_mandatory_data.add(fulfillment.item_number)
        if not subtask.subscription_start_date:
            workflow_missing_mandatory_data.add(fulfillment.item_number)
        if not subtask.subscription_end_date:
            workflow_missing_mandatory_data.add(fulfillment.item_number)
        if not subtask.due_date:
            workflow_missing_mandatory_data.add(fulfillment.item_number)

        return workflow_missing_mandatory_data

    def _ar_one_time_validation(self):
        fulfillment = self
        workflow_missing_mandatory_data = set()
        subtask = fulfillment._get_subtask()
        if not subtask.document_number:
            workflow_missing_mandatory_data.add(fulfillment.item_number)
        if not subtask.filing_date:
            workflow_missing_mandatory_data.add(fulfillment.item_number)
        if not subtask.due_date:
            workflow_missing_mandatory_data.add(fulfillment.item_number)
        if not subtask.no_evidence_reason and not self.evidence_ids:
            workflow_missing_mandatory_data.add(fulfillment.item_number)
        if not subtask.filing_type:
            workflow_missing_mandatory_data.add(fulfillment.item_number)

        return workflow_missing_mandatory_data


    def ucc_report_action(self):
        active_ids = self.env.context.get('active_ids')
        sale_lines = self.env['sale.order.line'].search([('fulfillment_workflow_id', 'in', active_ids)])
        if len(sale_lines.order_id) > 1:
            raise ValidationError(f"Multiple orders were included, please select items related to same order")
        ucc_fulfillment = self.env["cgs.fulfillment.ucc"]
        excluded_products = sale_lines.get_excluded_products()
        for line in sale_lines.get_sorted_records():
            subtask = line.fulfillment_workflow_id._get_subtask()
            if subtask and subtask._name == ucc_fulfillment._name:
                if line.product_template_id.name not in excluded_products:
                    ucc_fulfillment += subtask
            else:
                raise ValidationError(f"Non-UCC products were included, please select UCC products only")
        if ucc_fulfillment:
            return ucc_fulfillment.build_ucc_search_result_report()


    def action_open_ucc_email_wizard(self):
        fulfillment = self.env['cgs.fulfillment.workflow'].search([('id', 'in', self.env.context.get('active_ids'))])
        return fulfillment.load_email_template_wizard_with_validation()

    def load_email_template_wizard_with_validation(self):
        blank_email_for_vendor = False
        vendor_exists = True
        multiple_vendors = False
        multiple_orders = False
        vendor_list = []
        order_list = []
        res_ids = []
        for fulfillment in self:
            res_ids.append(fulfillment._get_subtask().id)
            vendor = fulfillment.vendor
            order_id = fulfillment.order_id.name
            if not vendor:
                vendor_exists = False
                break
            if not vendor.email:
                blank_email_for_vendor = True
                break
            if len(vendor_list) > 0 and vendor.email not in vendor_list:
                multiple_vendors = True
                break
            if len(order_list) > 0 and order_id not in order_list:
                multiple_orders = True
                break
            vendor_list.append(vendor.email)
            order_list.append(order_id)
        if not vendor_exists:
            raise ValidationError(f"One or more fulfillment items does not have a vendor")
        elif blank_email_for_vendor:
            raise ValidationError(f"Email doesn't exist for vendor")
        elif multiple_vendors:
            raise ValidationError(f"There should only be one Vendor in the collection")
        elif multiple_orders:
            raise ValidationError(f"There should only be one Order in the collection")

        else:
            view = self.env.ref('cgs_fulfillment.view_send_email_to_vendor')
            view_id = view.id
            template = self.env['mail.template'].search([('name', '=', 'Vendor: Send by email')])
            template_id = template.id
            attachment = None
            quantity_service_mapping = {}
            search_term_mapping = {}
            is_ucc_order = self._is_ucc_order()
            if is_ucc_order:
                subtask_ids = self.env['cgs.fulfillment.ucc'].search([('id', 'in', res_ids)])
                pdf = self.env.ref('cgs_fulfillment.cgs_report_email_attachment_ucc_fulfillment')._render_qweb_pdf(
                    res_ids=res_ids)[0]
                data = base64.b64encode(pdf)
                attachment = self.env['ir.attachment'].create({
                    'name': "Report attachment",
                    'type': 'binary',
                    'datas': data,
                    'store_fname': "Report attachment",
                    'res_model': 'cgs.fulfillment.mail.compose',
                    'mimetype': 'application/x-pdf'
                })
                search_term_mapping = subtask_ids.search_term_mapping()
                quantity_service_mapping = subtask_ids._create_quantity_service_mapping()
            ctx = {
                'default_model': 'cgs.fulfillment.workflow',
                'default_res_id': self[0].id,
                'default_use_template': bool(template_id),
                'default_template_id': template_id,
                'default_composition_mode': 'comment',
                'force_email': True,
                'active_ids': self.ids,
                'quantity_service_mapping': quantity_service_mapping,
                'search_term_mapping': search_term_mapping,
                'active_user': self.env.user.name,
                'attachment_id': attachment.id if attachment else None
            }
            if attachment:
                template.attachment_ids = [attachment.id] if attachment else None
            return {
                'type': 'ir.actions.act_window',
                'view_mode': 'form',
                'res_model': 'cgs.fulfillment.email.vendor',
                'views': [(view_id, 'form')],
                'view_id': self.env.ref('cgs_fulfillment.view_send_email_to_vendor').id,
                'target': 'new',
                'context': ctx
            }


    def _is_ucc_order(self):
        is_ucc_order = True
        for record in self:
            if record.subtask_model != 'cgs.fulfillment.ucc':
                is_ucc_order = False
                break
        return is_ucc_order

    @api.depends('resubmit_log_ids')
    def _compute_resubmit_count(self):
        for record in self:
            record.total_resubmit_count = len(record.resubmit_log_ids)

    @api.model
    def fields_get(self, allfields=None, attributes=None):
        """ This method hides binary type fields from the export functionality.

        We decided to hide this because when you export a lot of binary type records it consumes a lot of memory.
        """
        fields = super(CgsFulfillmentWorkflow, self).fields_get(allfields, attributes)
        # Iterate through the fields and check for binary types
        for field_name, field_info in fields.items():
            # If the field is of type 'binary', make it non-exportable
            if field_info.get('type') == 'binary':
                field_info['exportable'] = False  # This removes it from the export functionality
        return fields

    @api.depends('order_line_id.create_date')
    def compute_date_expected(self):
        for record in self:
            if record.order_line_id and record.order_line_id.create_date:
                start_date = record.order_line_id.create_date + timedelta(days=1)
                record.date_expected = record._calculate_end_date_from_business_days(
                    start_date, record.order_line_id.product_id.tat or 1
                )

    '''
    business_days = 1 -> It will check start_date is valid business day or not if yes then it will return that else the valid one.
    this functions will consider start_date in its calculation and business days must always be >=1
    '''
    def _calculate_end_date_from_business_days(self, start_date, business_days):
        """
            Calculate the end date after adding a specified number of business days.

            This function includes the `start_date` in its calculation. For example:
              - If `business_days` = 1, the function will return `start_date` if it is
                a valid business day (weekday and not a U.S. holiday). Otherwise, it
                will return the next valid business day.
              - If `business_days` > 1, the function will iterate through subsequent
                dates until the specified number of valid business days is reached.

            Notes:
                - Only weekdays (Monday–Friday) that are not U.S. holidays are counted
                  as valid business days.
                - The `business_days` parameter must always be >= 1.

            Args:
                start_date (datetime.date or datetime.datetime): The starting date.
                business_days (int): The number of business days to add (must be >= 1).

            Returns:
                datetime.date: The calculated end date that falls on a valid business day.

            Raises:
                ValueError: If `business_days` is less than 1.
        """
        if business_days < 1:
            raise ValueError('business_days must be > 0')

        us_holidays = holidays.UnitedStates()

        while True:
            if start_date.weekday() < 5 and start_date not in us_holidays:
                business_days -= 1
                if business_days == 0:
                    return start_date
            start_date += timedelta(days=1)

    @api.model
    def _recompute_fulfillment_priority_scores(self):
        sql_query = '''UPDATE cgs_fulfillment_workflow
            SET fulfillment_priority_score = 
            (CASE order_priority
                WHEN '10' THEN 0
                WHEN '20' THEN 1000
                WHEN '30' THEN 2000
                WHEN '40' THEN 3000
                ELSE 3000
            END)
        
            + 
            (CASE 
                WHEN date_expected IS NULL THEN 300
                WHEN (date_expected - CURRENT_DATE) <= 2 THEN 100
                WHEN (date_expected - CURRENT_DATE) <= 4 THEN 200
                ELSE 300
            END)
        
            + 
            (CASE 
                WHEN status_updated_timestamp IS NULL THEN 30
                WHEN (CURRENT_DATE - DATE(status_updated_timestamp)) >= 5 THEN 10
                WHEN (CURRENT_DATE - DATE(status_updated_timestamp)) >= 3 THEN 20
                ELSE 30
            END)
        
            +
            (CASE 
                WHEN create_date IS NULL THEN 3
                WHEN (CURRENT_DATE - DATE(create_date)) >= 5 THEN 1
                WHEN (CURRENT_DATE - DATE(create_date)) >= 3 THEN 2
                ELSE 3
            END)
            WHERE status != 'cancelled';
	    '''
        self.env.cr.execute(sql_query)
        self._recompute_fulfillment_priority_tooltip()

    def _recompute_fulfillment_priority_tooltip(self):
        sql_query='''UPDATE cgs_fulfillment_workflow
            SET fulfillment_priority_tooltip = 
                CASE
                    WHEN order_priority = '10' THEN 'Order Priority is Urgent'
                    WHEN date_expected IS NOT NULL AND date_expected < CURRENT_DATE THEN
                        'Expected Due Date is Past Due by ' || CURRENT_DATE - date_expected || ' days'
                    WHEN date_expected IS NOT NULL AND date_expected - CURRENT_DATE < 5 THEN
                        'Expected Due Date is Less than ' || date_expected - CURRENT_DATE || ' days'
                    WHEN order_priority = '20' THEN 'Order Priority is High'
                    WHEN order_priority = '30' THEN 'Order Priority is Medium'
                    ELSE 'Order Priority is Low'
                END
            WHERE status != 'cancelled';
        '''
        self.env.cr.execute(sql_query)

    def _compute_filer_needed(self):
        for record in self:
            product = record.order_line_id.product_template_id
            record.filer_needed = product.is_formation() or product.is_qualification()
            

