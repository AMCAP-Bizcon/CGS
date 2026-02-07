from odoo import models, fields, api
from odoo.exceptions import ValidationError
import logging
from datetime import timedelta, datetime
from odoo.addons.cgs.const import PRODUCT_NAME_FORMATION, EVIDENCE_TYPE_OPERATING_AGREEMENT, EVIDENCE_TYPE_SHARE_CERTIFICATE, EVIDENCE_TYPE_BY_LAWS
from odoo.addons.cgs_partner_integration.const import TRY_LATER, MANUAL, ERROR, IN_PROGRESS, COMPLETE, READY_FOR_DELIVERY, READY, CANCELLED, ACTION_REQUIRED, AUTOMATION_READY
import re
from datetime import date

_logger = logging.getLogger(__name__)


class CgsFulfillmentBase(models.AbstractModel):
    ''' Abstract model to provide field definitions and methods that are common to all fulfillment types.
        See CgsFulfillmentWorkflow for more information about the fulfillment module data model.
    '''
    _inherit = ['portal.mixin']

    _name = 'cgs.fulfillment.base'
    _description = 'Fulfillment Base'

    parent_id = fields.Many2one('cgs.fulfillment.workflow')

    name = fields.Char(related='parent_id.name')
    is_ownership_visible = fields.Boolean(related='parent_id.is_ownership_visible')
    entity_id = fields.Many2one(related='parent_id.entity_id')
    notes = fields.Text(related='parent_id.notes')
    entity_unit_id = fields.Many2one(related='parent_id.entity_unit_id')
    foreign_unit_id = fields.Many2one(related='parent_id.foreign_unit_id')
    cid = fields.Char(related='parent_id.cid', readonly=False)
    pin = fields.Char(related='parent_id.pin', readonly=False)
    account_id = fields.Many2one(related='parent_id.account_id')
    parent_account = fields.Char(related='parent_id.parent_account')
    order_line_id = fields.Many2one(related='parent_id.order_line_id')
    quantity = fields.Float(related='parent_id.quantity')
    is_subscription = fields.Boolean(compute='_compute_subscription')
    is_qualification = fields.Boolean(compute='_compute_qualification')
    order_id = fields.Many2one(related='parent_id.order_id')

    # Use compute rather than related field to filter out relevant types as domains to not operate on related fields
    order_message_ids = fields.One2many(comodel_name='mail.message', compute='_compute_order_message_ids')

    item_number = fields.Char(related='parent_id.item_number')
    account_manager_id = fields.Many2one(related='parent_id.account_manager_id')

    jurisdiction_ptav_id = fields.Many2one(related='parent_id.jurisdiction_ptav_id', store=True)
    jurisdiction_ptav_link = fields.Char(compute='_compute_jurisdiction_name_search_links')
    sub_jurisdiction_ptav_id = fields.Many2one(related='parent_id.sub_jurisdiction_ptav_id', store=True)
    jurisdiction_type_ptav_id = fields.Many2one(related='parent_id.jurisdiction_type_ptav_id', store=True)
    entity_unit_jurisdiction_id = fields.Many2one(related='entity_unit_id.jurisdiction_id')
    domestic_jurisdiction = fields.Many2one(related='entity_id.domestic_jurisdiction_id')
    domestic_jurisdiction_link = fields.Char(compute='_compute_jurisdiction_name_search_links')
    filing_speed_id = fields.Many2one(related='parent_id.filing_speed_id')

    evidence_ids = fields.One2many(related='parent_id.evidence_ids', readonly=False)
    supporting_document_ids = fields.One2many(related='parent_id.entity_id.supporting_document_ids', readonly=False)
    no_evidence_reason = fields.Selection(related='parent_id.no_evidence_reason', readonly=False)
    no_filing_reason = fields.Selection(string="Reason If Filing Information Not provided",
                                        selection=[
                                            ('unavailable', 'Filing information is not available for this unit.')])

    status = fields.Selection(related='parent_id.status', readonly=False)
    status_updated_timestamp = fields.Datetime(related='parent_id.status_updated_timestamp', readonly=False)
    date_sent_to_state = fields.Datetime(related='parent_id.date_sent_to_state')
    date_sent_to_client = fields.Datetime(related='parent_id.date_sent_to_client')
    date_filed = fields.Datetime(related='parent_id.date_filed', readonly=False)
    automation_status = fields.Selection(related='parent_id.automation_status', readonly=False)
    automation_exception_message = fields.Char(related='parent_id.automation_exception_message')
    automation_exception_code = fields.Char(related='parent_id.automation_exception_code')
    automation_exception_code_text = fields.Char(related='parent_id.automation_exception_code_text')

    specialist_id = fields.Many2one(related='parent_id.specialist_id', readonly=False)
    company_id = fields.Many2one(related='parent_id.company_id')

    document_number = fields.Char(related='entity_unit_id.state_file_number', readonly=False, tracking=True)
    unit_forced_name = fields.Char(related='entity_unit_id.forced_name', readonly=False, tracking=True)

    filing_date = fields.Date(related='entity_id.date_of_formation', string='Date of Formation',
                              readonly=False, tracking=True)
    qualification_date = fields.Date(related='foreign_unit_id.registration_date', string='Date of Qualification',
                                     readonly=False, tracking=True)
    parent_write_date = fields.Datetime(related='parent_id.write_date')

    subscription_start_date = fields.Date(related='order_line_id.subscription_start_date', readonly=False)
    subscription_end_date = fields.Date(related='order_line_id.subscription_end_date', readonly=False)
    due_date = fields.Date(related='order_line_id.due_date', readonly=False)

    is_due_date_required = fields.Boolean(compute='_compute_is_due_date_required')
    is_evidence_required = fields.Boolean(compute='_compute_is_evidence_required')

    is_document_number_set = fields.Boolean(compute='_compute_is_dn_set')
    is_filing_date_set = fields.Boolean(compute='_compute_is_fd_set')

    governance_ids = fields.One2many(related='parent_id.governance_ids', readonly=False)
    filing_info_id = fields.One2many(related='parent_id.filing_info_id', readonly=False)

    ownership_ids = fields.One2many(related='entity_id.ownership_ids', readonly=False)
    ownership_classification_ids = fields.One2many(related='entity_id.ownership_classification_ids', readonly=False)

    entity_type = fields.Selection(related='entity_id.entity_type')
    entity_previous_name = fields.Char(related='entity_id.previous_name', readonly=False)

    disbursement_ids = fields.One2many(related='parent_id.disbursement_ids', readonly=False)

    tax_contact_id = fields.Many2one(related='entity_id.tax_contact_id', readonly=False)

    fulfillment_exceptions = fields.One2many(related='parent_id.fulfillment_exceptions', readonly=False, store=False)
    exception_reason_id = fields.Many2one('cgs.fulfillment.exception.reason',string='Exception Reason',
                                          compute='_compute_default_exception_reason', store=False)
    exception_description = fields.Char(string='Exception Message',
                                        compute='_compute_default_exception_reason', store=False)

    currency_id = fields.Many2one('res.currency', related='order_id.currency_id')

    base_cost = fields.Monetary(related='order_line_id.base_cost', string="Base State Cost", readonly=False, tracking=True)
    base_cost_update_reason = fields.Selection(
        related='order_line_id.base_cost_update_reason',
        string="Base Cost Update Reason",
        readonly=False,
        tracking=True
    )
    expedited_cost = fields.Monetary(related='order_line_id.expedite_cost', string="Expedited State Cost")
    state_cost = fields.Monetary(related='order_line_id.state_cost', string="Total State Cost", tracking=True)
    cost = fields.Monetary(related='order_line_id.cost', string="Total State Cost")
    tat = fields.Integer(related='order_line_id.product_id.tat', string="Default TAT (Days)")
    show_tat = fields.Boolean(compute='_compute_show_tat')
    email_address = fields.Char(related='entity_id.email_address', readonly=False)
    multi_member_llc = fields.Boolean(related='filing_info_id.multi_member_llc', readonly=False)

    first_wages_date = fields.Char(related='filing_info_id.first_wages_date', readonly=False)

    agriculture_employees_count_next_twelve_months = fields.Integer(related='filing_info_id.agriculture_employees_count_next_twelve_months', readonly=False)

    other_employees_count_next_twelve_months = fields.Integer(related='filing_info_id.other_employees_count_next_twelve_months', readonly=False)

    is_employee_tax_liability_1000_dollars = fields.Boolean(related='filing_info_id.is_employee_tax_liability_1000_dollars', readonly=False)

    is_w2_expected_in_next_twelve_months = fields.Boolean(related='filing_info_id.is_w2_expected_in_next_twelve_months', readonly=False)

    naics_code = fields.Char(related='filing_info_id.naics_code', readonly=False)

    hire_within_twelve_months = fields.Boolean(related='filing_info_id.hire_within_twelve_months', readonly=False)

    vehicle_55k_Pounds = fields.Boolean(related='filing_info_id.vehicle_55k_Pounds', readonly=False)

    gambling = fields.Boolean(related='filing_info_id.gambling', readonly=False)

    alcohol_tobacco_firearm = fields.Boolean(related='filing_info_id.alcohol_tobacco_firearm', readonly=False)

    file_form720 = fields.Boolean(related='filing_info_id.file_form720', readonly=False)

    highest_employee_count_next_twelve_months = fields.Integer(
        related='filing_info_id.highest_employee_count_next_twelve_months', readonly=False)

    veteran_owned = fields.Boolean(related='filing_info_id.veteran_owned', readonly=False)

    alternative_name = fields.Char(related='filing_info_id.alternative_name', readonly=False)

    members_married = fields.Boolean(related='filing_info_id.members_married', readonly=False)

    responsible_party = fields.Many2one(related='entity_id.responsible_party_contact_id', readonly=False)

    effective_date = fields.Date(related='entity_unit_id.effective_date', readonly=False)

    llc_members = fields.Integer(related='filing_info_id.llc_members', readonly=False)

    liability_of_members = fields.Selection(related='filing_info_id.liability_of_members', readonly=False)

    custom_liability_of_members = fields.Text(related='filing_info_id.custom_liability_of_members', readonly=False)


    webhook_option = fields.Many2one('cgs.fulfillment.webhook.option', string='Webhook Options')

    ra_name = fields.Char(string="Agent Name", compute="compute_ra_info", store=True)
    ra_address = fields.Char(string="Agent Address", compute="compute_ra_info", store=True)

    agent_status = fields.Char(string='Agent Subscription Status', compute="compute_agent_status")

    pa_address = fields.Char(string='Principal Address', compute="compute_pa_info", store=False)
    pa_address_is_unit = fields.Boolean(compute="compute_pa_info", store=False)

    ma_address = fields.Char(string='Mailing Address', compute="compute_ma_info", store=False)
    ma_address_is_unit = fields.Boolean(compute="compute_ma_info", store=False)

    ra = fields.Char(related='entity_unit_id.ra')
    ar = fields.Char(related='entity_unit_id.ar')
    ra_status = fields.Char(string='RA Subscription Status', compute='_compute_subscriptions_status')
    ar_status = fields.Char(string='AR Subscription Status', compute='_compute_subscriptions_status')

    supported_vendor_ids = fields.One2many(related='parent_id.supported_vendor_ids', readonly=False)
    vendor = fields.Many2one(related='parent_id.vendor', readonly=False)

    vendor_emailed = fields.Datetime(related='parent_id.vendor_emailed', readonly=False)
    is_ribbon = fields.Boolean(related='parent_id.is_ribbon', readonly=False)
    workersCompensationOption = fields.Boolean(related='filing_info_id.workersCompensationOption', readonly=False)

    insuranceCompanyName = fields.Char(related='filing_info_id.insuranceCompanyName', readonly=False)

    policyNumber = fields.Char(related='filing_info_id.policyNumber', readonly=False)

    dateCoverageBeganDate = fields.Date(related='filing_info_id.dateCoverageBeganDate', readonly=False)

    tracking_number = fields.Char(related='parent_id.tracking_number', readonly=False)

    carrier_service = fields.Selection(related='parent_id.carrier_service', readonly=False)

    show_vendor_kit_send = fields.Boolean(compute='_compute_show_vendor_kit_send')

    is_fd_readonly = fields.Boolean(compute='_compute_is_fd_readonly')

    show_state_link = fields.Boolean(compute="_compute_show_state_link")

    confirmation_number = fields.Char(related='parent_id.confirmation_number', readonly=False, store=False)

    action_required_reason_id = fields.Many2one(related='parent_id.action_required_reason_id', readonly=False)

    ro_fulfillment_ordered_by_id = fields.Many2one(related='order_id.ro_ordered_by_id', store=False)

    date_expected = fields.Date(related='parent_id.date_expected', readonly=False, tracking=True)

    can_edit_base_cost = fields.Boolean(compute="_compute_can_edit_base_cost")

    base_cost_changed = fields.Boolean(store=False)

    def _compute_can_edit_base_cost(self):
        from_ar = self.env.context.get('from_ar_dashboard', False)
        for rec in self:
            rec.can_edit_base_cost = (
                from_ar
                and rec.parent_id.product_template_id.is_ar_filing
                and  rec.order_line_id.fulfillment_status not in ['cancelled', 'complete']
                and  rec.order_line_id.invoice_status != 'invoiced'
            )
    
    @api.onchange('base_cost')
    def _onchange_base_cost(self):
        for rec in self:
            rec.base_cost_changed = True


    def _compute_is_fd_readonly(self):
        for record in self:
            # If DOF is empty, allow user to edit
            if not record.is_filing_date_set:
                record.is_fd_readonly = False
                continue
            # If fulfillment is domestic and a non-subscription, allow user to edit
            if not record.is_subscription and record.filing_type == 'domestic':
                record.is_fd_readonly = False
                continue
            # If the entity does not have a domestic unit, allow user to edit
            domestic_unit = record.entity_id._get_domestic_unit()
            if not domestic_unit:
                record.is_fd_readonly = False
                continue
            # All other cases the filing_date is read only
            record.is_fd_readonly = True


    def _compute_show_vendor_kit_send(self):
        for record in self:
            record.show_vendor_kit_send = False
            if (
                    record.order_line_id.product_template_id._is_kit_domestic() or record.order_line_id.product_template_id._is_kit_domestic_express() or record.order_line_id.product_template_id._is_kit_international()) and \
                    record.status == ACTION_REQUIRED and record.automation_status == COMPLETE:
                record.show_vendor_kit_send = True

    def action_vendor_kit_send(self):
        self.ensure_one()
        lang = self.env.context.get('lang')
        attachments = []
        is_share_certificate = False
        is_operating_agreement = False

        vendor = self.vendor
        if not vendor:
            raise ValidationError(f"Kit order does not have a vendor")
        if not vendor.email:
            raise ValidationError(f"Email doesn't exist for vendor")

        delivery_contact = self.order_id.partner_shipping_ids[0]
        if not delivery_contact.street or not delivery_contact.city or not delivery_contact.state_id.name or not delivery_contact.city or not delivery_contact.country_id.name:
            raise ValidationError(f'Ship to or Delivery contact address for {delivery_contact.name} is required.')

        if not delivery_contact.phone:
            raise ValidationError(f'Phone number for {delivery_contact.name} is required.')

        for evidence in self.evidence_ids:
            if evidence.type == EVIDENCE_TYPE_SHARE_CERTIFICATE[0]:
                is_share_certificate = True
                for attachment in evidence.attachment_ids:
                    attachments.append(attachment.id)
            if evidence.type in [EVIDENCE_TYPE_OPERATING_AGREEMENT[0], EVIDENCE_TYPE_BY_LAWS[0]]:
                is_operating_agreement = True
                for attachment in evidence.attachment_ids:
                    attachments.append(attachment.id)

        if not is_operating_agreement or not is_share_certificate:
            raise ValidationError(f'Unable to send email to vendor : Order is missing either share certificate or operating agreement/ by-laws')

        for order_line in self.entity_id.order_ids.order_line:
            if order_line.product_template_id.name == PRODUCT_NAME_FORMATION and order_line.fulfillment_workflow_id.status in [READY_FOR_DELIVERY, COMPLETE]:
                for attachment in order_line.fulfillment_workflow_id.evidence_ids.attachment_ids:
                    attachments.append(attachment.id)
                break

        config = self.env['ir.config_parameter'].sudo()
        vendor_kit_sender_email = config.get_param('cgs.vendor_kit_sender_email')
        vendor_account_number = config.get_param('cgs.vendor_kit_account_number')
        vendor_sender_company_name = config.get_param('cgs.vendor_kit_sender_company_name')
        view = self.env.ref('cgs_fulfillment.view_cgs_email_vendor_kit')
        view_id = view.id
        template = self.env['mail.template'].search([('name', '=', 'Fulfillment Unit: Vendor Kit')])
        if attachments:
            template.attachment_ids = attachments

        #We are using Corporate Creations Company detail for sender detail as per the requirements outlined by the business: GALAXY-808. - https://corpcreations.atlassian.net/browse/GALAXY-808?focusedCommentId=24772
        corporate_creation_company = self.env['res.company'].browse(3)
        template_id = template.id

        registration_year = None
        domestic_unit = self.entity_id._get_domestic_unit()
        if domestic_unit:
            registration_year = domestic_unit.registration_date.year if domestic_unit.registration_date else None


        ctx = {
            'default_model': self._name,
            'default_res_id': self.ids[0],
            'default_use_template': bool(template_id),
            'default_template_id': template_id,
            'default_composition_mode': 'comment',
            'force_email': True,
            'model_description': self.order_id.with_context(lang=lang).type_name,
            'attachment_ids': attachments,
            'email_from': vendor_kit_sender_email,
            'account_number': vendor_account_number,
            'active_ids': self.parent_id.ids,
            'street': corporate_creation_company.street,
            'street2': corporate_creation_company.street2,
            'city': corporate_creation_company.city,
            'state': corporate_creation_company.state_id.name,
            'zip': corporate_creation_company.zip,
            'phone': corporate_creation_company.phone,
            'company_name': vendor_sender_company_name,
            'registration_year': registration_year
        }
        return {
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'cgs.fulfillment.email.vendor.kit',
            'views': [(view_id, 'form')],
            'view_id': view_id,
            'target': 'new',
            'context': ctx,
        }

    @property
    def is_ra_cgs_type_address(self):
        ra = getattr(self.entity_unit_id, "ra_id", None)
        return ra.cgs_type == 'address' if ra else False

    @api.depends(
        "status",
        "order_line_id.agent_id.name",
        "order_line_id.agent_id.street",
        "entity_unit_id.ra_id.cgs_type",
        "entity_unit_id.ra_id.name",
        "entity_unit_id.ra_id.street",
        "entity_unit_id.ra_id.street2",
        "entity_unit_id.ra_id.state_id.code",
        "entity_unit_id.ra_id.zip",
        "entity_unit_id.ra_id.country_id.code",
    )
    def compute_ra_info(self):
        for record in self:
            if not record.order_line_id.product_template_id.is_agent_service:
                if record.status not in ("complete", "ready_for_delivery", "cancelled") or (not record.ra_name and not record.ra_address):
                    record.ra_name = record.entity_unit_id.ra_id.name
                    record.ra_address = record.entity_unit_id.ra_id._get_address_display()
            else:
                # [GALAXY-3345] Sync the agent name and address update from unit with agent service fulfillment
                record.ra_name = record.order_line_id.agent_id.name
                record.ra_address = record.order_line_id.agent_id._get_address_display()

    @api.depends('order_line_id.is_active_subscription', 'order_line_id.product_template_id.is_agent_service')
    def compute_agent_status(self):
        for record in self:
            if record.order_line_id.is_active_subscription and record.order_line_id.product_template_id.is_agent_service:
                record.agent_status = 'Active'
            else:
                record.agent_status = 'Inactive'

    def compute_pa_info(self):
        for record in self:
            record.pa_address = ''
            record.pa_address_is_unit = False
            if record.entity_unit_id.principal_address:
                record.pa_address = record.entity_unit_id.principal_address._get_name()
                record.pa_address_is_unit = True
            elif record.entity_id.principal_address:
                record.pa_address = record.entity_id.principal_address._get_name()

    def compute_ma_info(self):
        for record in self:
            record.ma_address = ''
            record.ma_address_is_unit = False
            if record.entity_unit_id.mailing_address:
                record.ma_address = record.entity_unit_id.mailing_address._get_name()
                record.ma_address_is_unit = True
            elif record.entity_id.mailing_address:
                record.ma_address = record.entity_id.mailing_address._get_name()

    def _compute_default_exception_reason(self):
        for record in self:
            record.exception_reason_id = None
            record.exception_description = ""
            for exception in record.fulfillment_exceptions[::-1]:
                if not exception.resolved_date:
                    record.exception_reason_id = exception.reason_id.id
                    record.exception_description = exception.description
                    break

    @api.depends('ra', 'ar')
    def _compute_subscriptions_status(self):
        for fulfillment in self:
            fulfillment.ra_status = 'Active' if fulfillment.ra == 'Y' else 'Inactive' if fulfillment.ra == 'N' else ''
            fulfillment.ar_status = 'Active' if fulfillment.ar == 'Y' else 'Inactive' if fulfillment.ar == 'N' else ''

    def _compute_order_message_ids(self):
        for fulfillment in self:
            fulfillment.order_message_ids = fulfillment.order_id.message_ids.filtered(
                lambda m: (
                    m.message_type == 'comment'
                    or (
                        m.message_type == 'notification'
                        and m.author_id.name == 'ApiUser'
                        and 'Document Type:' in (m.body)
                    )
                )
            )
            if not fulfillment.order_message_ids:
                fulfillment.order_message_ids = []

    def _compute_is_dn_set(self):
        for fulfillment in self:
            if fulfillment.document_number:
                fulfillment.is_document_number_set = True
            else:
                fulfillment.is_document_number_set = False

    def _compute_is_fd_set(self):
        for fulfillment in self:
            if fulfillment.filing_date:
                fulfillment.is_filing_date_set = True
            else:
                fulfillment.is_filing_date_set = False

    @api.depends('evidence_ids', 'status')
    def _compute_is_evidence_required(self):
        for fulfillment in self:
            fulfillment.is_evidence_required = \
                len(fulfillment.evidence_ids) == 0 and fulfillment.status in ['ready_for_delivery', 'complete']

    @api.depends('order_line_id')
    def _compute_is_due_date_required(self):
        for fulfillment in self:
            fulfillment.is_due_date_required = fulfillment.order_line_id.product_template_id._is_ar()

    @api.depends('order_line_id')
    def _compute_subscription(self):
        for fulfillment in self:
            fulfillment.is_subscription = fulfillment.order_line_id.product_template_id._is_subscription()

    @api.depends('order_line_id')
    def _compute_qualification(self):
        for fulfillment in self:
            fulfillment.is_qualification = fulfillment.order_line_id.product_template_id.is_qualification()


    @api.onchange('filing_date')
    def _compute_subscription_dates(self):
        for fulfillment in self:
            order_line = fulfillment.order_line_id
            if order_line.product_template_id._is_subscription() and not order_line.subscription_start_date and not order_line.subscription_end_date:
                order_line.sudo()._set_subscription_dates_from_unit(fulfillment.entity_unit_id)

    def clear_exception_fields(self):
        vals = {}
        if self.exception_reason_id:
            vals['exception_reason_id'] = False
        if self.exception_description:
            vals['exception_description'] = ''
        if vals:
            self.write(vals)

    def clear_action_required_reason_field(self):
        if self.action_required_reason_id:
            self.write({
                'action_required_reason_id': False
            })

    @api.onchange('status')
    def _onchange_status(self):
        for fulfillment in self:
            # if status is changing to any other status than waiting for client, then consider the exception resolved
            if fulfillment.status != 'waiting_for_client':
                self.clear_exception_fields()

            if fulfillment.status != 'action_required':
                self.clear_action_required_reason_field()

    def write(self, vals):
        if self.order_id.state == 'cancel':
            raise ValidationError('This workflow task is associated with a cancelled order and cannot be modified.')
        if self.status == 'cancelled' and self.order_line_id and self.order_line_id.product_uom_qty == 0 and not self.env.context.get("bypass_readonly_restriction"):
            raise ValidationError(
                'This workflow task is associated with a cancelled order line item and cannot be modified.')
        old_attachments = self.evidence_ids.attachment_ids.ids
        old_file_names = {}
        for attachment in self.evidence_ids.attachment_ids:
            old_file_names[attachment.id] = attachment.display_name

        exception_created = False
        if "exception_reason_id" in vals or "exception_description" in vals:
            if self.create_exception_log(vals):
                exception_created = True

        if 'status' in vals and vals['status'] and self.is_ribbon:
            vals['is_ribbon'] = False

        # GALAXY-4029: Odoo populates related fields one by one, causing multiple log notes.
        # We disable tracking on sale.order.line and handle it directly here.
        tracked_line_vals = {
            f: vals[f]
            for f in self.env['sale.order.line'].TRACKED_FIELDS
            if f in vals and self._fields[f].related and self._fields[f].related.startswith('order_line_id.')
        }
        if tracked_line_vals:
            old_values = self.order_line_id._get_tracking_values()

        res = super(CgsFulfillmentBase, self.with_context(skip_line_tracking=True)).write(vals)

        if tracked_line_vals:
            new_values = self.order_line_id._get_tracking_values()
            changes_by_order = self.order_line_id._detect_field_changes(old_values, new_values)
            self.order_line_id._post_tracking_messages(changes_by_order)

        new_attachments = self.evidence_ids.attachment_ids.ids

        additions = []
        deletions = []
        for id in new_attachments:
            if id not in old_attachments:
                additions.append(id)
        if len(additions) > 0:
            self.message_post(body="Evidence uploaded", attachment_ids=additions)
        for id in old_attachments:
            if id not in new_attachments:
                deletions.append(id)
        if len(deletions) > 0:
            deletion_file_names = []
            for id in deletions:
                deletion_file_names.append(old_file_names.get(id))
            self.message_post(body="Deleted the following file(s): " + ', '.join(deletion_file_names))

        if self.entity_unit_id and self.order_line_id.product_template_id._is_subscription():
            self.entity_unit_id._compute_subscriptions()

        fulfillment = self.parent_id
        order = fulfillment.order_id
        if 'status' in vals and vals['status'] in ['ready_for_delivery', 'complete']:
            fulfillment._change_entity_status()
        if 'coa_filing_date' in vals and vals['coa_filing_date']:
            for order_line in self.order_id.order_line:
                if order_line.product_template_id._is_ra() or order_line.product_template_id._is_ar():
                    coa_filing_date = self.coa_filing_date
                    order_line.write({
                        'subscription_start_date': coa_filing_date,
                        'subscription_end_date': coa_filing_date.replace(coa_filing_date.year + 1) - timedelta(days=1)
                    })
        if 'status' in vals:
            self._webhook_conditions(vals['status'], fulfillment, fulfillment.automation_status)
            if vals['status'] == CANCELLED:
                self._status_cancel()
        elif 'evidence_ids' in vals:
            if self.status == 'complete':
                fulfillment.send_notification_to_partner(event='complete')
        if 'naics_code' in vals:
            self.order_id.entity_id.naics_code = vals['naics_code']
        if exception_created:
            self.action_send_exception_webhook()
        if ('status' in vals and vals['status'] == 'cancelled' or self.order_line_id.product_uom_qty == 0.0) and self.order_line_id.is_active_subscription:
            self.order_line_id._compute_is_active_subscription()
        if (self.order_line_id.product_template_id._is_next_filing_ar_filing_product() and self.status == 'complete' and self.entity_unit_id.ar_applicable != 'no'):
            self.entity_unit_id.fetch_new_filing_date = True
        if 'evidence_ids' in vals and not self.parent_id.date_filed and not self.order_line_id.product_template_id._is_kit():
            self.parent_id.date_filed = datetime.now()

        #keep write dates between parent and child fulfillment records in syc
        self.parent_id.with_context(bypass_update_subtask=True).update({'write_date': self.write_date})

        return res

    ordered_for_account_primary_contact_email = fields.Char(compute='_get_ordered_for_account_primary_contact_email',
                                                            store=False)

    def _status_cancel(self):
        self.order_line_id.product_uom_qty = 0

    def _get_ordered_for_account_primary_contact_email(self):
        for fulfillment in self:
            contact = self.order_id.ordered_for_id.child_ids.filtered(
                lambda c: 'Primary' in [cn.name for cn in c.category_id])[:1]
            email = contact.email if contact and contact.email else 'PRIMARY_CONTACT_EMAIL_PLACEHOLDER'
            fulfillment.ordered_for_account_primary_contact_email = email

    ordered_for_account_primary_contact_name = fields.Char(compute='_get_ordered_for_account_primary_contact_name',
                                                           store=False)

    def _get_ordered_for_account_primary_contact_name(self):
        for fulfillment in self:
            contact = self.order_id.ordered_for_id.child_ids.filtered(
                lambda c: 'Primary' in [cn.name for cn in c.category_id])[:1]
            if contact.first_name and contact.last_name:
                fulfillment.ordered_for_account_primary_contact_name = contact.first_name
            else:
                fulfillment.ordered_for_account_primary_contact_name = contact.name

    order_id_right_index = fields.Char(compute='_get_order_id_right_index', store=False)

    def _get_order_id_right_index(self):
        for fulfillment in self:
            long_order_id = self.order_id.name
            if '-' not in long_order_id:
                fulfillment.order_id_right_index = long_order_id
            else:
                fulfillment.order_id_right_index = long_order_id[long_order_id.rindex('-') + 1:]

    ordered_by_account_support_contact_email = fields.Char(compute='_get_ordered_by_account_support_contact_email',
                                                           store=False)
    ordered_by_account_from_email_address = fields.Char(compute='_get_ordered_by_account_email_from_address',
                                                        store=False)

    def _get_ordered_by_account_support_contact_email(self):
        for fulfillment in self:
            contact = self.order_id.ordered_by_parent_id.child_ids.filtered(
                lambda c: 'Support' in [cn.name for cn in c.category_id])[:1]
            email = contact.email if contact and contact.email else 'ORDERED_BY_CONTACT_EMAIL_PLACEHOLDER'
            fulfillment.ordered_by_account_support_contact_email = email

    def _get_ordered_by_account_email_from_address(self):
        for fulfillment in self:
            contact = self.order_id.ordered_by_parent_id.child_ids.filtered(
                lambda c: 'Email From' in [cn.name for cn in c.category_id])[:1]
            email = contact.email if contact and contact.email else ''
            fulfillment.ordered_by_account_from_email_address = email

    ordered_by_account_support_contact_phone = fields.Char(compute='_get_ordered_by_account_support_contact_phone',
                                                           store=False)

    def _get_ordered_by_account_support_contact_phone(self):
        for fulfillment in self:
            contact = self.order_id.ordered_by_parent_id.child_ids.filtered(
                lambda c: 'Support' in [cn.name for cn in c.category_id])[:1]
            phone = contact.phone if contact and contact.phone else ''
            fulfillment.ordered_by_account_support_contact_phone = phone

    is_exception_required = fields.Boolean(compute='_is_exception_required', store=False)

    def _is_exception_required(self):
        for fulfillment in self:
            if fulfillment.status not in ['cancelled', 'ready_for_delivery',
                                          'complete'] and fulfillment.automation_status in ['none', 'error']:
                fulfillment.is_exception_required = True
            else:
                fulfillment.is_exception_required = False

    def action_exception_send(self):
        self.ensure_one()
        view = self.env.ref('cgs_fulfillment.email_compose_message_wizard_form_custom')
        view_id = view.id
        lang = self.env.context.get('lang')

        account = self.order_id.ordered_by_parent_id or self.order_id.ordered_for_id
    

        MailTemplate = self.env['mail.template']

        template_field_map = {
            'cgs.fulfillment.boat': 'exception_email_template_boat_id',
            'cgs.fulfillment.dba': 'exception_email_template_dba_id',
            'cgs.fulfillment.unit': 'exception_email_template_unit_id',
            'cgs.fulfillment.ucc': 'exception_email_template_ucc_id',
        }

        if self._name not in template_field_map:
            raise ValidationError('Unknown fulfillment type')
            
        template = getattr(account, template_field_map[self._name], False)

        if not template:
        # Fallback to default templates by XML ID
            xmlid_map = {
                'cgs.fulfillment.boat': 'cgs_fulfillment.mail_template_fulfillment_exception_boat_cs',
                'cgs.fulfillment.dba': 'cgs_fulfillment.mail_template_fulfillment_exception_dba_cs',
                'cgs.fulfillment.unit': 'cgs_fulfillment.mail_template_fulfillment_exception_unit_cs',
                'cgs.fulfillment.ucc': 'cgs_fulfillment.mail_template_fulfillment_exception_ucc_cs',
            }
            xmlid = xmlid_map.get(self._name)
            if not xmlid:
                raise ValidationError('Unknown fulfillment type')
            try:
                template = self.env.ref(xmlid)
            except ValueError:
                raise ValidationError(f"Default template XML ID '{xmlid}' not found")
        # the template for each fulfillment subclass is stored on the Account (res.partner) record

        template_id = template.id
        if template.lang:
            lang = template._render_lang([self.order_id.id])[self.order_id.id]
        ctx = {
            'default_model': self._name,  # 'cgs.fulfillment.boat'/ 'cgs.fulfillment.dba' / 'cgs.fulfillment.unit'
            'default_res_id': self.ids[0],
            'default_use_template': bool(template_id),
            'default_template_id': template_id,
            'default_composition_mode': 'comment',
            'force_email': True,
            'model_description': self.order_id.with_context(lang=lang).type_name,
        }
        return {
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'cgs.fulfillment.mail.compose.message',
            'views': [(view_id, 'form')],
            'view_id': view_id,
            'target': 'new',
            'context': ctx,
        }

    def action_open_visit_state_link_wizard(self):
        if not self.show_state_link:
            raise ValidationError("No State links found!")
        view = self.env.ref('cgs.view_cgs_visit_state_link')
        return {
            'name': 'State Links',
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'cgs.visit.state.link.wizard',
            'views': [(view.id, 'form')],
            'view_id': view.id,
            'target': 'new',
            'context':  {
                'default_state_id': self.entity_unit_jurisdiction_id.id,
            },
        }

    def _create_evidence(self, attachment):
        fulfillment = self
        evidence = self.env['cgs.entity.evidence'].create({
            'jurisdiction_id': fulfillment.order_line_id._get_juridsiction().id,
            'entity_id': fulfillment.entity_id.id,
            'attachment_ids': [attachment.id],
            'fulfillment_workflow_id': fulfillment.parent_id.id
        })
        self.write({'evidence_ids': [(4, evidence.id)]})

    def update_document_values(self, document_number, filing_date):
        self.write({
            'document_number': document_number,
            'filing_date': filing_date,
        })

    def _webhook_conditions(self, status, fulfillment, automation_status):
        if status == 'default':
            fulfillment.send_notification_to_partner(event='order-updated')
        if status not in ['cancelled', 'default', 'waiting_for_client'] and not fulfillment.is_exception_resolved:
            fulfillment._remove_exception_message()
            fulfillment.send_notification_to_partner(event='exception-resolved')
            fulfillment.is_exception_resolved = True
        if status == 'waiting_for_state' and automation_status != 'try_later' \
                and self._webhook_product_conditions(status, automation_status, fulfillment.product_template_id):
            fulfillment.send_notification_to_partner(event='waiting-for-state')
        if status == 'complete' or status == 'ready_for_delivery':
            fulfillment._remove_exception_message()
        if status == 'ready_for_delivery':
            fulfillment.send_notification_to_partner(event='ready-for-delivery')
        if status == 'complete':
            fulfillment.send_notification_to_partner(event='complete')

    def _webhook_product_conditions(self, status, automation_status, product):
        if status == 'waiting_for_state' and automation_status != 'try_later':
            return not product._is_wcl()

    def _compute_show_tat(self):
        if self.tat is not None:
            self.show_tat = True
        else:
            self.show_tat = False

    def action_expected_by_update_send_mail(self):
        self.ensure_one()
        view = self.env.ref('cgs_fulfillment.expected_by_update_email_compose_message_wizard_form')
        view_id = view.id
        lang = self.env.context.get('lang')
        template = self.env['mail.template'].search([('name', '=', 'Expected By Date Update')])
        template_id = template.id
        if template.lang:
            lang = template._render_lang([self.order_id.id])[self.order_id.id]
        ctx = {
            'default_model': self._name,
            'default_res_id': self.ids[0],
            'default_use_template': bool(template_id),
            'default_template_id': template_id,
            'default_composition_mode': 'comment',
            'force_email': True,
            'model_description': self.order_id.with_context(lang=lang).type_name
        }
        return {
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'cgs.fulfillment.mail.compose.message',
            'views': [(view_id, 'form')],
            'view_id': view_id,
            'target': 'new',
            'context': ctx
        }

    @api.onchange('is_w2_expected_in_next_twelve_months')
    def _onchange_is_w2_expected_in_next_twelve_months(self):
        self.agriculture_employees_count_next_twelve_months = None
        self.other_employees_count_next_twelve_months = None
        self.is_employee_tax_liability_1000_dollars = None
        self.first_wages_date = None


    @api.onchange('email_address')
    def onchange_email(self):
        for entity in self:
            email = entity.email_address
            if not email or re.match("^.+\\@(\\[?)[a-zA-Z0-9\\-\\.]+\\.([a-zA-Z]{2,3}|[0-9]{1,3})(\\]?)$", email) is not None:
                return {}
            else:
                raise ValidationError('Please enter a valid email address')

    show_resubmit = fields.Boolean(compute='_compute_show_resubmit')
    def _compute_show_resubmit(self):
        self.show_resubmit = True
        if self.automation_status == COMPLETE:
            if self.status == READY_FOR_DELIVERY or self.status == COMPLETE:
                self.show_resubmit = False
        if self.automation_status == IN_PROGRESS:
            if self.status == READY:
                self.show_resubmit = False

    def _compute_show_state_link(self):
        for record in self:
            state_link_count = 0
            if record.entity_unit_jurisdiction_id:
                state_link_count = self.env['cgs.state.link'].search_count([
                    ('state_id', '=', record.entity_unit_jurisdiction_id.id)
                ])
            record.show_state_link = True if state_link_count > 0 else False

    def action_resubmit(self):
        ready_and_action_required = self.automation_status == AUTOMATION_READY and self.status == ACTION_REQUIRED
        automation_statuses = [TRY_LATER, MANUAL, ERROR]
        if self.automation_status in automation_statuses or ready_and_action_required:
            fulfillment = self.parent_id  # fulfillment workflow
            if fulfillment.is_submitted_for_automation:
                self.env['cgs.fulfillment.workflow.resubmit.logs'].create({
                    'fulfillment_id': fulfillment.id,
                    'automation_status': self.automation_status,
                    'fulfillment_status': self.status,
                })
            request_data = fulfillment.order_id._get_order(event='order-resubmit')
            request_data = self._get_order_data(fulfillment, request_data)
            if fulfillment.order_id._send_to_event_bridge(request_data) == 200:
                fulfillment.write({
                    'status': 'ready',
                    'automation_status':'in_progress',
                    'automation_exception_message': '',
                    'automation_exception_code': '',
                    'automation_exception_code_text': ''
                })

    def action_open_custom_webhook(self):
        return {
            'name': 'Custom Webhook',
            'type': 'ir.actions.act_window',
            'res_model': 'cgs.fulfillment.custom.webhook',
            'view_mode': 'form',
            'view_id': self.env.ref('cgs_fulfillment.view_custom_webhook_form').id,
            'target': 'new',
            'context': {'fulfillment_workflow_id': self.parent_id.id, 'status': self.status},
        }

    def create_exception_log(self, vals):
        fulfillment = self.parent_id
        fulfillment.is_exception_resolved = False
        exception = {
            'reason_id': int(self.exception_reason_id.id) if self.exception_reason_id.id else None,
            'description': self.exception_description,
            'order_id': self.order_id.id,
            'fulfillment_id': self.id,
            'workflow_id': self.parent_id.id,
            'exception_date': fields.Datetime.now(),
            'exception_type': "exception_internal"
        }
        exception_fields_updated = False
        if "exception_reason_id" in vals:
            if exception["reason_id"] != vals["exception_reason_id"]:
                exception["reason_id"] = vals['exception_reason_id']
                exception_fields_updated = True
        if "exception_description" in vals:
            if self.exception_description != vals["exception_description"]:
                exception["description"] = vals['exception_description']
                exception_fields_updated = True
        if exception_fields_updated:
            self.fulfillment_exceptions.create(exception)
            return True

    def action_send_exception_webhook(self):
        order = self.parent_id.order_id
        workflow_unit = self.parent_id._get_subtask()
        order_data = order._get_order(event='exception')
        line_details = order_data['details']
        order_data = workflow_unit._get_order_data(self.parent_id, order_data)
        order_data['details'] = line_details
        order._send_to_event_bridge(order_data)

    def get_fulfillment_models(self):
        for fulfillment_model_name in self.pool.descendants(["cgs.fulfillment.base"], "_inherit"):
            model = self.env[fulfillment_model_name]
            if not model._abstract and not model._transient:
                yield model

    def _compute_jurisdiction_name_search_links(self):
        state_link_model = self.env['cgs.state.link']
        for record in self:
            if record.parent_id.product_template_id.is_ar_filing:
                link_name = 'annual-reports'
            else:
                link_name = 'name-search'
            record.domestic_jurisdiction_link = state_link_model.get_state_link(link_name, record.domestic_jurisdiction.name)
            record.jurisdiction_ptav_link = state_link_model.get_state_link(link_name, record.jurisdiction_ptav_id.name)

    def action_open_domestic_jurisdiction_link(self):
        return {
            'type': 'ir.actions.act_url',
            'target': 'new',
            'url': self.domestic_jurisdiction_link
        }

    def action_open_jurisdiction_link(self):
        return {
            'type': 'ir.actions.act_url',
            'target': 'new',
            'url': self.jurisdiction_ptav_link
        }

    def _notify_by_email_add_values(self, base_mail_values):
        message_id = base_mail_values.get('mail_message_id')
        message = self.env['mail.message'].browse(message_id or []).exists()
        if message:
            ctx = self.env.context or {}
            from_ui = ctx.get('mail_post_autofollow', False) and not ctx.get('mail_post_autofollow_disable', False)
            if (
                from_ui
                and message.message_type == 'comment'
                and message.subtype_id
                and not message.subtype_id.internal  # mt_comment has internal=False
            ):
                # Get the actual record to access item_number and order_id
                record = self.env[message.model].browse(message.res_id)
                subject = base_mail_values.get('subject') or message.subject or ''
                parts = []
                if record.order_id.name:
                    parts.append(f"Order: {record.order_id.name}")
                if record.item_number:
                    parts.append(f"Item {record.item_number}")
                if parts:
                    # Update base_mail_values subject before calling super
                    base_mail_values['subject'] = f"{subject} ({' - '.join(parts)})"
        # Call super after subject is already updated
        base_mail_values = super()._notify_by_email_add_values(base_mail_values)
        return base_mail_values

