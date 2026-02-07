import re

from odoo import models, fields, api
from odoo.addons.cgs.const import PRODUCT_NAME_DISSOLUTION_OR_CANCELLATION, \
    PRODUCT_NAME_WITHDRAWAL, SUBSCRIPTION_DISABLED, \
    ENTITY_UNIT_STATUS_DISSOLVED_VOLUNTARILY, ENTITY_UNIT_STATUS_WITHDRAWN
from odoo.addons.cgs_fulfillment.const import EMPTY_EIN, INVALID_EIN
from odoo.addons.cgs_partner_integration.const import FISCAL_YEAR, MANAGEMENT_STRUCTURE
from odoo.exceptions import ValidationError


class CgsFulfillmentUnit(models.Model):
    ''' Fulfillment model for data coomon to unit related fulfillment.  This is the default fulfillment model that
        will be created unless a service/product has a specific fulfillment type configured.

        See CgsFulfillmentWorkflow for more information about the fulfillment module data model.
    '''

    _inherit = ['cgs.fulfillment.base', 'mail.activity.mixin', 'mail.thread']
    _name = 'cgs.fulfillment.unit'
    _description = 'Fulfillment model for unit related filings'

    filing_type = fields.Selection(related='entity_unit_id.filing_type', readonly=False, store=True, tracking=True)

    show_liability_of_members = fields.Boolean(default=False, compute="_compute_show_liability_of_members", store=False)

    show_custom_liability_of_members = fields.Boolean(default=False, compute="_compute_show_liability_of_members", store=False)

    business_activity = fields.Char(related='entity_id.business_activity', readonly=False,
                                    string='Business Purpose General')

    business_purpose_specific = fields.Char(related='entity_id.business_purpose_specific', readonly=False)

    business_license_required = fields.Boolean(related='entity_id.business_license_required', readonly=False)

    management_structure = fields.Selection(related='entity_id.management_structure', readonly=False)

    fein = fields.Char(related='entity_id.fein', readonly=False)

    fiscal_month_day = fields.Char(related='entity_id.fiscal_month_day', string='Fiscal Year MM/DD', readonly=True, store=False)

    md_own_personal_property = fields.Boolean(related='entity_id.md_own_personal_property', readonly=False)

    md_local_unit = fields.Boolean(related='entity_id.md_local_unit', readonly=False)

    md_gross_sales = fields.Boolean(related='entity_id.md_gross_sales', readonly=False)

    md_dispose_personal_property = fields.Boolean(related='entity_id.md_dispose_personal_property', readonly=False)

    is_ein = fields.Boolean(compute='_compute_is_ein')

    ssn = fields.Char(related='entity_id.ssn', readonly=False)

    ein_required = fields.Boolean(default=False)

    is_coa = fields.Boolean(compute='_compute_is_coa')

    is_cogs = fields.Boolean(compute='_compute_is_cogs', string='Is COGS', help='Is Good Standing Certificate')

    coa_filing_date = fields.Date(related='parent_id.coa_filing_date', readonly=False)

    validate_management_structure = fields.Boolean(compute="_compute_validate_management_structure")

    is_ar_filing = fields.Boolean(related='parent_id.product_template_id.is_ar_filing', readonly=False, store=False)
    is_agent_service = fields.Boolean(related='parent_id.product_template_id.is_agent_service', readonly=False)

    method_of_filing = fields.Selection(related='parent_id.method_of_filing', readonly=False, store=False)

    filer_needed = fields.Boolean(related='parent_id.filer_needed')

    filer_id = fields.Many2one(related='parent_id.filer_id', readonly=False)

    fincen_id = fields.Char(compute='_compute_fincen_id', string="FinCEN ID")


    payment_status = fields.Selection(related='parent_id.payment_status')

    ar_pre_payment_required_id = fields.Many2one(related='account_id.ar_pre_payment_required_id')
    implied_ar_pre_payment_required = fields.Many2one(related='account_id.implied_ar_pre_payment_required', string='AR Prepayment Required')

    ar_state_requirements = fields.Text(related='order_line_id.ar_state_requirements')
    ar_state_req_notes = fields.Text(related='order_line_id.ar_state_req_notes')
    ar_custom_fee_one = fields.Monetary(related='order_line_id.ar_custom_fee_one')
    ar_custom_fee_one_notes = fields.Text(related='order_line_id.ar_custom_fee_notes')
    ar_filing_state_fee = fields.Monetary(related='order_line_id.ar_filing_state_fee')
    ar_filing_state_fee_notes = fields.Text(related='order_line_id.ar_filing_state_fee_notes')
    ar_filing_state_tax_fee = fields.Monetary(related='order_line_id.ar_filing_state_tax_fee')
    ar_filing_state_convenience_fee = fields.Monetary(related='order_line_id.ar_filing_state_convenience_fee')
    ar_filing_status_reviewed = fields.Boolean(tracking=True)
    ar_filing_state_penalty = fields.Monetary(related='order_line_id.ar_filing_state_penalty')
    ar_fiscal_year_verified = fields.Boolean(tracking=True)
    ar_next_filing_date = fields.Date(related='entity_unit_id.next_filing_date')

    def _compute_is_coa(self):
        self.is_coa = False
        if self.order_line_id.product_template_id._is_coa():
            self.is_coa = True


    is_admin = fields.Boolean(compute='_compute_is_admin')

    def _compute_is_admin(self):
        self.is_admin = False
        if self.env.user.has_group('base.group_system'):
            self.is_admin = True

    def _compute_is_cogs(self):
        """
        Compute whether the product associated with the order line is a
        Good Standing Certificate (COGS).

        This method sets the 'is_cogs' field to True if the related
        product template is identified as a COGS, otherwise sets it to False.
        """
        for record in self:
            product_template = record.order_line_id.product_template_id
            record.is_cogs = bool(product_template._is_cogs()) if product_template else False

    @api.onchange('status')
    def onchange_status(self):
        if self.status in ['complete', 'ready_for_delivery'] and self.order_line_id.product_template_id._is_ein():
            self.ein_required = True
        else:
            self.ein_required = False

    def _check_liability_of_members(self):
        self.show_liability_of_members = False
        self.show_custom_liability_of_members = False
        liability_of_members_visibility = False
        fulfillment_workflow_id = self.parent_id
        if fulfillment_workflow_id.product_template_id.is_formation() and self.entity_id._is_llc() and self.jurisdiction_ptav_id.name == 'Hawaii':
            self.show_liability_of_members = True
            liability_of_members_visibility = True
        if liability_of_members_visibility and self.liability_of_members == 'liable_for_specific_debts':
            self.show_custom_liability_of_members = True
        else:
            self.show_custom_liability_of_members = False

    def _compute_validate_management_structure(self):
        for record in self:
            record.validate_management_structure = record.order_id._is_llc_formation_or_qualification()

    @api.onchange('liability_of_members')
    def onchange_liability_of_members(self):
        self._check_liability_of_members()

    @api.depends('liability_of_members')
    def _compute_show_liability_of_members(self):
        for record in self:
            record._check_liability_of_members()


    def _compute_is_ein(self):
        fulfillment_workflow_id = self.parent_id
        if fulfillment_workflow_id.order_line_id.product_template_id._is_ein():
            self.is_ein = True
        else:
            self.is_ein = False


    @api.onchange('filing_date')
    def _onchange_filing_date(self):
        if not self.entity_unit_id or self.entity_unit_id.filing_type != 'domestic':
            return
        self.entity_unit_id.registration_date = self.filing_date
        if not self.is_filing_date_set and self.filing_date and self.order_line_id.product_template_id._is_subscription() and self._is_formation_order():
            self.order_line_id._set_subscription_dates_from_unit(self.entity_unit_id)
            self.subscription_start_date = self.order_line_id.subscription_start_date
            self.subscription_end_date = self.order_line_id.subscription_end_date

    @api.onchange('document_number')
    def _onchange_document_number(self):
        self.entity_unit_id.state_file_number = self.document_number


    def update_fulfillment_unit(self, data):
        entity_data = data['entity']
        if self.parent_id.name:
            if self.env.ref(data['productType']) == self.parent_id.product_template_id:
                self.write(
                    {
                        'business_purpose_specific': entity_data['businessPurposeSpecific'] if 'businessPurposeSpecific' in entity_data else "",
                        'alternative_name': entity_data['alternativeName'] if 'alternativeName' in entity_data else "",
                        'members_married': entity_data['membersMarried'] if 'membersMarried' in entity_data else "",
                        'llc_members': entity_data['memberCount'] if 'memberCount' in entity_data else "",
                        'highest_employee_count_next_twelve_months': entity_data['highestEmployeeCountNextTwelveMonths'] if 'highestEmployeeCountNextTwelveMonths' in entity_data else "",
                        'veteran_owned': entity_data['veteranOwned'] if 'veteranOwned' in entity_data else False,
                        'naics_code': entity_data['naicsCode'] if 'naicsCode' in entity_data else "",
                        'hire_within_twelve_months': entity_data['hireWithinTwelveMonths'] if 'hireWithinTwelveMonths' in entity_data else False,
                        'vehicle_55k_Pounds': entity_data['vehicle55kPounds'] if 'vehicle55kPounds' in entity_data else False,
                        'gambling': entity_data['gambling'] if 'gambling' in entity_data else False,
                        'alcohol_tobacco_firearm': entity_data['alcoholTobaccoFirearm'] if 'alcoholTobaccoFirearm' in entity_data else False
                    }
                )


    def _validate_pattern(self, pattern, value):
        if re.match(pattern, value):
            return True
        return False

    def write(self, vals):
        self.ensure_one()

        # EIN validation
        is_ein = self.order_line_id.product_template_id._is_ein()
        ein_value = vals.get("fein")
        status = vals.get("status", self.status)
        if is_ein and status in ['complete', 'ready_for_delivery']:
            if 'fein' in vals and not vals.get('fein'):
                raise ValidationError(EMPTY_EIN)
            elif ein_value:
                if not self._validate_pattern(pattern=r'^\d{2}-\d{7}$', value=ein_value):
                    raise ValidationError(INVALID_EIN)
        result = super(CgsFulfillmentUnit, self).write(vals)
        if vals.get("parent_id") or vals.get("status") in ['complete', 'ready_for_delivery']:
            for record in self:
                record.update_ra_address()

        if vals.get("status") in ['complete']:
            self.set_complete()

        if vals.get('due_date') and status == 'complete':
            self.parent_id.send_notification_to_partner(event='order-updated')

        return result

    def set_complete(self):
        if self.order_line_id.product_template_id._is_dissolution():
            self.entity_unit_id.status = ENTITY_UNIT_STATUS_DISSOLVED_VOLUNTARILY[0]
            self._cancel_all_subscription_of_entity_unit(is_dissolution=True)
        elif self.order_line_id.product_template_id._is_withdrawal():
            self.entity_unit_id.status = ENTITY_UNIT_STATUS_WITHDRAWN[0]
            self._cancel_all_subscription_of_entity_unit(is_withdrawal=True)

    def _get_order_data(self, fulfillment, request_data):
        request_data['details'] = fulfillment._get_order_line_data()
        request_data['ancillaryJurisdictionData'] = []
        entity_unit_id = self.parent_id.entity_id._get_domestic_unit()
        # Populate entity data
        request_data['entity'] = fulfillment.entity_id._get_entity_json(request_data, entity_unit_id)
        # Populate filing data
        request_data['entity'] = dict(request_data['entity'], **self.filing_info_id.get_filing_info())
        if self.coa_filing_date:
            request_data['entity']['coaFilingDate'] = self.coa_filing_date.strftime('%m/%d/%Y')
        for order_line in self.order_id.order_line:
            if order_line.display_type != 'line_section':
                if order_line.product_template_id._is_ra() and order_line.product_uom_qty > 0:
                    request_data['isRALineItemPresent'] = True
                if order_line.due_date:
                    request_data['entity']['dueDate'] = order_line.due_date.strftime('%m/%d/%Y')
                if (order_line.product_template_id._is_cogs() and order_line.product_uom_qty > 0
                        and order_line.fulfillment_workflow_id
                        and order_line.fulfillment_workflow_id.entity_unit_id._is_domestic()):
                    s3_path = ""
                    for evidence in order_line.fulfillment_workflow_id.evidence_ids:
                        if evidence.attachment_ids and evidence.attachment_ids[-1].s3_path:
                            s3_path = evidence.attachment_ids[-1].s3_path
                    request_data['entity']['goodStandingCertificateS3Path'] = s3_path

        if entity_unit_id:
            subscriptions = entity_unit_id._get_subscriptions(order_by='subscription_end_date DESC')
            ra_subscription_found = ar_subscription_found = False
            for subscription in subscriptions:
                if (not ra_subscription_found and subscription.product_template_id._is_ra()
                        and subscription.product_uom_qty > 0):
                    ra_subscription_found = True
                    if subscription.subscription_start_date:
                        request_data['entity']['raSubscriptionStartDate'] = subscription.subscription_start_date.strftime(
                            '%m/%d/%Y')
                    if subscription.subscription_end_date:
                        request_data['entity']['raSubscriptionEndDate'] = subscription.subscription_end_date.strftime(
                            '%m/%d/%Y')
                if not ar_subscription_found and subscription.product_template_id._is_ar():
                    ar_subscription_found = True
                    if subscription.subscription_start_date:
                        request_data['entity']['arSubscriptionStartDate'] = subscription.subscription_start_date.strftime(
                            '%m/%d/%Y')
                    if subscription.subscription_end_date:
                        request_data['entity']['arSubscriptionEndDate'] = subscription.subscription_end_date.strftime(
                            '%m/%d/%Y')
                if ra_subscription_found and ar_subscription_found:
                    break

        for governance_id in self.order_id.governance_ids:
            governance_data = governance_id.partner_id._get_partner_json()
            if governance_id.appointment_type:
                governance_data['contactType'] = MANAGEMENT_STRUCTURE[governance_id.appointment_type]
            request_data['entity']['contacts'].append(governance_data)

        return request_data

    def _is_formation_order(self):
        fulfillment = self.parent_id
        formation_order = False
        for order_line in fulfillment.order_id.order_line:
            workflow = order_line.fulfillment_workflow_id
            if workflow and workflow.order_line_id.product_template_id.is_formation():
                formation_order = True
                break
        return formation_order

    def need_ra_address(self):
        self.ensure_one()
        return self.order_line_id.product_template_id._is_ra()

    def get_ra_address(self):
        self.ensure_one()
        return self.env["cgs.ra.address"].get_address(self.company_id, self.jurisdiction_ptav_id.product_attribute_value_id)

    def update_ra_address(self):
        self.ensure_one()
        unit = self.entity_unit_id
        if unit:
            if self.need_ra_address() and self.order_id != unit.last_ra_sale_order:
                unit.write(
                    {"ra_id": self.get_ra_address(), "last_ra_sale_order": self.order_id.id}
                )
            # XXX: Check if all lines for the same jurisdiction are fulfilled.
            jurisdiction_id = self.jurisdiction_ptav_id.product_attribute_value_id
            all_unit_lines_completed = all(
                line.fulfillment_workflow_id._is_fulfilled()
                for line in self.order_id.order_line
                if line.jurisdiction_id.product_attribute_value_id == jurisdiction_id
            )
            # XXX: Check if the unit is already updated.
            is_unit_up_to_date = unit.sos_ra_id == unit.ra_id
            if all_unit_lines_completed and not is_unit_up_to_date:
                unit.sos_ra_id = unit.ra_id

    def _cancel_all_subscription_of_entity_unit(self, is_withdrawal=False, is_dissolution=False):
        subscriptions = self.entity_unit_id._get_subscriptions(include_quote=True, include_cancelled_lines=False, order_by='create_date DESC')
        ra_subscription = ar_subscription = False
        for subscription in subscriptions:
            if subscription.is_active_subscription:
                # Marking all active subscriptions as inactive and setting auto-renew disabled
                subscription.is_active_subscription = False
                subscription.sub_renewal_default = SUBSCRIPTION_DISABLED[0]
            # Cancel latest RA and AR subscriptions if they are quotes or unpaid orders
            if not ra_subscription and subscription.product_template_id._is_ra():
                subscription._check_payment_and_cancel()
                ra_subscription = True
            if not ar_subscription and subscription.product_template_id._is_ar():
                subscription._check_payment_and_cancel()
                ar_subscription = True

        if ra_subscription or ar_subscription:
            if is_withdrawal or is_dissolution:
                message = self._get_dissolution_withdrawal_message(is_withdrawal=is_withdrawal)
                self.entity_unit_id.message_post(**message)
                self.entity_id.message_post(**message)


    def _get_dissolution_withdrawal_message(self, is_withdrawal=False):
        self.ensure_one()
        type = PRODUCT_NAME_WITHDRAWAL
        if not is_withdrawal:
            type = PRODUCT_NAME_DISSOLUTION_OR_CANCELLATION

        message = f"""<p>Order Number: {self.order_id.name}</p>
                    <p>File Number: {self.document_number}</p>
                    <p>Jurisdiction: {self.domestic_jurisdiction.name}</p>
                    <p>Date of Cancellation: {fields.Datetime.now()}</p>
                    <p>Type: {type}</p>"""
        return {
            "body": message
        }

    @api.depends('filer_id')
    def _compute_fincen_id(self):
        for record in self:
            fincen_id = ''
            if record.filer_id:
                fincen_id = record.filer_id.fincen_id or 'Note: the filer does not have a FinCEN ID'
            record.fincen_id = fincen_id

    def action_open_note_wizard(self):
        return {
            'name': 'Add Note',
            'type': 'ir.actions.act_window',
            'res_model': 'cgs.fulfillment.action.required',
            'view_mode': 'form',
            'view_id': self.env.ref('cgs_fulfillment.view_action_required_note_wizard_form').id,
            'target': 'new',
        }

    is_see_note = fields.Boolean(compute="_compute_is_see_note", store=False)

    @api.depends('action_required_reason_id')
    def _compute_is_see_note(self):
        for record in self:
            record.is_see_note = (
                    record.action_required_reason_id and record.action_required_reason_id.name == "See Notes")
