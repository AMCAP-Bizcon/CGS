import re
import traceback
from xml.dom.minidom import Entity
from datetime import datetime
from odoo import api, fields, models, _, Command
from odoo.exceptions import ValidationError, UserError
from odoo.addons.cgs.const import CRITERIA_ACCOUNT, \
    ENTITY_EXISTS_MSG, \
    ENTITY_EXISTS_TITLE, \
    CRITERIA_CONTACT, \
    PRINCIPAL_ADDR_TYPE, \
    MAILING_ADDR_TYPE, \
    log_chatter_to_model, \
    show_pop_up, \
    convert_dt_to_utc, \
    get_current_user_timezone, \
    model_instance_with_name_exists
from odoo.exceptions import ValidationError
from odoo.addons.cgs.const import PRODUCTS_WITH_OWNERSHIP
from odoo.osv.expression import FALSE_DOMAIN

class EntityEntity(models.Model):
    _name = "cgs.entity"
    _description = "Entity"
    _inherit = ['mail.activity.mixin', 'mail.thread']
    _check_company_auto = True
    _order = 'name'

    @api.constrains('name', 'status', 'account_id', 'entity_type', 'domestic_jurisdiction_id')
    def _contrains_name(self):
        for entity in self:
            domain = [
                ('name', '=', entity.name),
                ('entity_type', '=', entity.entity_type),
                ('id', '!=', entity.id),
                ('status', '!=', 'cancelled'),
                ('account_id', '=', entity.account_id.id),
                ('domestic_jurisdiction_id', '=', entity.domestic_jurisdiction_id.id)
            ]

            existing = self.search(domain, limit=1)
            if existing:
                raise ValidationError(
                    f"An entity with name {entity.name} and type {entity.entity_type} already exists for account {entity.account_id.name}"
                    + (
                        f" in jurisdiction {entity.domestic_jurisdiction_id.name}" if entity.domestic_jurisdiction_id else "")
                )

    @api.constrains('unit_ids')
    def _check_units(self):
        for entity in self:
            is_domestic_defined = False
            if entity._check_for_existing_domestic_unit():
                is_domestic_defined = True
            if not is_domestic_defined:
                raise ValidationError('Please create a domestic unit in the units tab.')

    name = fields.Char(required=True, String='Entity Name', tracking=True)

    active = fields.Boolean(default=True)

    previous_name = fields.Char(String='Entity Name', tracking=True)

    company_id = fields.Many2one(related='account_id.company_id', string='Company', store=True, readonly=False)

    account_id = fields.Many2one('res.partner', string='Account', domain=CRITERIA_ACCOUNT, required=True, tracking=True)

    domestic_jurisdiction_id = fields.Many2one('res.country.state', compute='_compute_domestic_jurisdiction',
                                               store=True, readonly=False, string='Domestic Jurisdiction',
                                               domain=[('country_id.name', '=', 'United States')], tracking=True)

    is_domestic_defined = fields.Boolean(compute='_compute_is_domestic_defined')

    unit_ids = fields.One2many('cgs.entity.unit', 'entity_id', string='Units',
                               tracking=True)

    total_unit_count = fields.Integer(compute='_compute_unit_count', string='Unit Count', store=True)

    governance_ids = fields.One2many(
        'cgs.entity.governance',
        'entity_id',
        string='Governance',
        tracking=True,
        domain=lambda self: [('order_id', '=', self.env.context.get('active_id'))]
        if self.env.context.get('active_model') == 'sale.order' and self.env.context.get('active_id')
        else []
    )

    ownership_classification_ids = fields.One2many('cgs.entity.ownership.classification', 'entity_id',
                                                   string='Ownership Classification', tracking=True)

    ownership_ids = fields.One2many('cgs.entity.ownership', 'entity_id',
                                    string='Contact', tracking=True)

    boat_ids = fields.One2many('cgs.boat', 'entity_id', tracking=True)

    has_boats = fields.Boolean(compute='_compute_has_boats', store=False)

    evidence_ids = fields.One2many('cgs.entity.evidence', 'entity_id', string='Evidence', tracking=True)

    supporting_document_ids = fields.One2many('cgs.entity.supporting.document', 'entity_id',
                                              string='Supporting Documents', tracking=True)

    order_ids = fields.One2many('sale.order', 'entity_id', tracking=True)
    filtered_order_count = fields.Integer(compute='_compute_filtered_order_count', string='Order Count')

    active_order_filing_info = fields.One2many('cgs.filing.info', 'order_id', compute='_get_active_order_filing_info', search='_search_active_order_filing_info')

    multi_member_llc = fields.Boolean(related='active_order_filing_info.multi_member_llc', readonly=False)

    first_wages_date = fields.Char(related='active_order_filing_info.first_wages_date', readonly=False)

    agriculture_employees_count_next_twelve_months = fields.Integer(
        related='active_order_filing_info.agriculture_employees_count_next_twelve_months', readonly=False)

    other_employees_count_next_twelve_months = fields.Integer(
        related='active_order_filing_info.other_employees_count_next_twelve_months', readonly=False)

    is_employee_tax_liability_1000_dollars = fields.Boolean(
        related='active_order_filing_info.is_employee_tax_liability_1000_dollars', readonly=False)

    is_w2_expected_in_next_twelve_months = fields.Boolean(related='active_order_filing_info.is_w2_expected_in_next_twelve_months',
                                                          readonly=False)

    naics_code = fields.Char(related='active_order_filing_info.naics_code', readonly=False)

    hire_within_twelve_months = fields.Boolean(related='active_order_filing_info.hire_within_twelve_months', readonly=False)

    vehicle_55k_Pounds = fields.Boolean(related='active_order_filing_info.vehicle_55k_Pounds', readonly=False)

    gambling = fields.Boolean(related='active_order_filing_info.gambling', readonly=False)

    alcohol_tobacco_firearm = fields.Boolean(related='active_order_filing_info.alcohol_tobacco_firearm', readonly=False)

    file_form720 = fields.Boolean(related='active_order_filing_info.file_form720', readonly=False)

    highest_employee_count_next_twelve_months = fields.Integer(
        related='active_order_filing_info.highest_employee_count_next_twelve_months', readonly=False)

    veteran_owned = fields.Boolean(related='active_order_filing_info.veteran_owned', readonly=False)

    alternative_name = fields.Char(related='active_order_filing_info.alternative_name', readonly=False)

    members_married = fields.Boolean(related='active_order_filing_info.members_married', readonly=False)

    llc_members = fields.Integer(related='active_order_filing_info.llc_members', readonly=False)

    liability_of_members = fields.Selection(related='active_order_filing_info.liability_of_members', readonly=False)

    custom_liability_of_members = fields.Text(related='active_order_filing_info.custom_liability_of_members', readonly=False)

    workersCompensationOption = fields.Boolean(related='active_order_filing_info.workersCompensationOption', readonly=False)

    insuranceCompanyName = fields.Char(related='active_order_filing_info.insuranceCompanyName', readonly=False)

    policyNumber = fields.Char(related='active_order_filing_info.policyNumber', readonly=False)

    show_ownership_tab = fields.Boolean(compute='_compute_show_ownership_tab')

    dateCoverageBeganDate = fields.Date(related='active_order_filing_info.dateCoverageBeganDate', readonly=False)

    start_bill_date = fields.Date(tracking=True)

    fiscal_year_end = fields.Date(tracking=True) #deprecated

    business_activity = fields.Char(tracking=True)

    entity_type = fields.Selection(selection='_get_type_values', required=True)

    notes = fields.Text(default="\nGeneral Notes: \n\nDirectors: \n\nOfficers: \n\nManagers: \n\nStock Info: \n")

    status = fields.Selection(default='pending', selection=[
        ('transient', 'Transient'),
        ('pending', 'Pending'),
        ('active', 'Active'),
        ('cancelled', 'Cancelled'),
    ])

    # addresses
    principal_address = fields.Many2one('res.partner', string='Principal Address', tracking=True,
                                        domain="[('parent_id', '=', account_id), ('cgs_type', '=', 'address')]")
    mailing_address = fields.Many2one('res.partner', string='Mailing Address', tracking=True,
                                      domain="[('parent_id', '=', account_id), ('cgs_type', '=', 'address')]")

    subscription_ids = fields.One2many('sale.order.line', compute='_find_subscriptions')

    dba_ids = fields.One2many('cgs.entity.dba', 'entity_id', string='DBA')

    business_purpose_specific = fields.Char(tracking=True)

    business_license_required = fields.Boolean(tracking=True)

    email_address = fields.Char(tracking=True)

    management_structure = fields.Selection(selection=[('member', 'Member'), ('manager', 'Manager')], tracking=True)

    fein = fields.Char(string='EIN', tracking=True)

    fiscal_year_end_month = fields.Selection([(str(num).zfill(2), str(num).zfill(2)) for num in range(1, 13)], tracking=True)

    fiscal_year_end_day = fields.Selection([(str(num).zfill(2), str(num).zfill(2)) for num in range(1, 32)], tracking=True)

    fiscal_month_day = fields.Char(compute='_compute_fiscal_month_day', string='Fiscal Year End', store=True)

    md_own_personal_property = fields.Boolean(
        string="Does the business own, lease, or use personal property located in Maryland?")
    md_local_unit = fields.Boolean(
        string="Does the business require or maintain a trader’s (retail sales) or other licenses with a local unit of government?")
    md_gross_sales = fields.Boolean(
        string="Did the business have gross sales in Maryland? Total or amount of business transacted in Maryland: $")
    md_dispose_personal_property = fields.Boolean(
        string="Did the entity dispose, sell, or transfer ALL of its business personal property prior to January 1?")
    ssn = fields.Char(string="SSN")

    tax_contact_id = fields.Many2one('res.partner',
                                     domain="[('parent_id', '=', account_id), ('cgs_type', '=', 'contact')]",
                                     tracking=True)

    responsible_party_contact_id = fields.Many2one('res.partner',
                                     domain="[('parent_id', '=', account_id), ('cgs_type', '=', 'contact')]",
                                     tracking=True)

    failed_entity_name = fields.Char(tracking=True, String='Failed Entity Name')

    naics_code = fields.Char(compute='_compute_naics_code', store=True, readonly=False,
                             help="NAICS Code can be modified within fulfillment filing info")

    is_admin = fields.Boolean(compute='_compute_is_admin')

    active_order_has_ein = fields.Boolean(compute='_compute_active_order_has_ein')

    managed_unit_count = fields.Integer(compute='_compute_managed_unit_count', string='Managed Units', store=True)

    date_of_formation = fields.Date(compute='_compute_date_of_formation', store=True, readonly=False,
                                    string='Date of Formation', inverse='_onchange_registration_date')
    bill_group_id = fields.Many2one("cgs.bill.group", domain="[('account_id', '=', account_id)]")

    @api.constrains('fiscal_year_end_month', 'fiscal_year_end_day')
    def _check_fiscal_year_end_fields(self):
        for record in self:
            month_filled = bool(record.fiscal_year_end_month)
            day_filled = bool(record.fiscal_year_end_day)
            if month_filled != day_filled:
                raise ValidationError("Both Fiscal Month and Fiscal Day must be provided.")

            # Check for valid day in given month (only if both are provided)
            if month_filled and day_filled:
                try:
                    # Use a fixed leap year to ensure Feb 29 is valid if chosen
                    datetime(2020, int(record.fiscal_year_end_month), int(record.fiscal_year_end_day))
                except ValueError:
                    raise ValidationError("Invalid day for the selected month.")

    @api.depends('fiscal_year_end_month', 'fiscal_year_end_day')
    def _compute_fiscal_month_day(self):
        for rec in self:
            if rec.fiscal_year_end_day and rec.fiscal_year_end_month:
                rec.fiscal_month_day = f"{rec.fiscal_year_end_month}/{rec.fiscal_year_end_day}"
            else:
                rec.fiscal_month_day = ""

    def _compute_filtered_order_count(self):
        for record in self:
            record.filtered_order_count = len(record.order_ids.filtered_domain([('state', '!=', 'cancel')]))

    def _compute_show_ownership_tab(self):
        for record in self:
            record.show_ownership_tab = False
            if self._context.get('active_id'):
                active_order = self.env['sale.order'].browse(self._context.get('active_id'))
                if active_order:
                    for line in active_order.order_line:
                        if line.product_template_id.name in PRODUCTS_WITH_OWNERSHIP:
                            record.show_ownership_tab = True
                            break

    def _compute_active_order_has_ein(self):
        for record in self:
            record.active_order_has_ein = False
            if self._context.get('active_id'):
                active_order = self.env['sale.order'].browse(self._context.get('active_id'))
                if active_order:
                    for line in active_order.order_line:
                        if line.product_template_id._is_ein():
                            record.active_order_has_ein = True
                            break

    def _get_active_order_filing_info(self):
        for record in self:
            if self._context.get('active_id'):
                record.active_order_filing_info = self.env['cgs.filing.info'].search(
                    [('order_id', '=', self._context.get('active_id'))], limit=1)
            else:
                record.active_order_filing_info = False

    def _search_active_order_filing_info(self, operator, value):
        # We need this search method to bypass the error:
        # "Non-stored field cgs.entity.active_order_filing_info cannot be searched."
        # `active_order_filing_info` is context dependent so we cant make it stored.
        # We don't need to find any entity if we filter by filing info.
        return FALSE_DOMAIN

    def _compute_has_boats(self):
        for record in self:
            record.has_boats = bool(record.boat_ids)

    def write(self, vals):
        result = super().write(vals)
        if 'responsible_party_contact_id' in vals:
            self.tag_contact(self.responsible_party_contact_id, 'ein')
        if 'tax_contact_id' in vals:
            self.tag_contact(self.tax_contact_id, 'tax')
        return result

    def tag_contact(self, contact, tag):
        category_data_id = f"cgs.{tag}"
        category = self.env.ref(category_data_id).id
        contact.write({'category_id': [Command.link(category)]})

    def _compute_is_admin(self):
        self.is_admin = False
        if self.env.user.has_group('base.group_system'):
            self.is_admin = True

    @api.onchange('email_address')
    def onchange_email(self):
        for entity in self:
            if re.match("^.+\\@(\\[?)[a-zA-Z0-9\\-\\.]+\\.([a-zA-Z]{2,3}|[0-9]{1,3})(\\]?)$",
                        entity.email_address) is not None:
                return {}
            else:
                raise UserError(_('Invalid Email', 'Please enter a valid email address'))

    def _compute_naics_code(self):
        for entity in self:
            entity.naics_code = False
            filing_info = self.env['cgs.filing.info'].search([('order_id.entity_id', '=', entity.id),
                                                              ('naics_code', '!=', False),],
                                                             order='write_date DESC', limit=1)
            if filing_info:
                entity.naics_code = filing_info.naics_code

    def _is_corp(self):
        return self.entity_type.lower() == 'corp'

    def _is_llc(self):
        return self.entity_type.lower() == 'llc'

    def _is_nonprofit(self):
        return self.entity_type.lower() == 'nonprofit'

    def _find_subscriptions(self):
        for record in self:
            subscriptions = self.env['sale.order.line'].search([('entity_id', '=', record.id),
                                                                ('product_template_id.subscription_type', '!=', 'none'),
                                                                ('order_id.state', 'in', ['sale', 'done'])],
                                                               order='subscription_end_date DESC').ids
            if subscriptions:
                record.subscription_ids = subscriptions
            else:
                record.subscription_ids = None

    @api.depends('unit_ids')
    def _compute_unit_count(self):
        for record in self:
            record.total_unit_count = len(record.unit_ids)

    @api.depends('unit_ids', 'unit_ids.ra', 'unit_ids.status')
    def _compute_managed_unit_count(self):
        for record in self:
            record.managed_unit_count = sum(1 for unit in record.unit_ids if unit.ra == 'Y' and unit.status == 'active')

    def _compute_principal_address(self):
        self.principal_address = self._get_address_of_type(PRINCIPAL_ADDR_TYPE)

    def _compute_mailing_address(self):
        self.mailing_address = self._get_address_of_type(MAILING_ADDR_TYPE)

    def _get_address_of_type(self, addr_type):
        for addr_id in self.address_ids.ids:
            address = self.env['res.partner'].search([('id', '=', addr_id)])
            if address.address_type == addr_type:
                return address.formatted_address

    def _get_type_values(self):
        # All possible entity types must be configured as product attributes so that they can be mapped to
        # a unique cost and fee, similar to jurisdiction and filing speed
        types = self.env["product.attribute.value"].search([('attribute_id.name', '=', 'Entity Type')])
        selections = []
        for type in types:
            selections.append((type.name, type.name))
        return selections

    @api.depends('unit_ids.filing_type')
    def _compute_domestic_jurisdiction(self):
        for entity in self:
            for unit in entity.unit_ids:
                if unit.filing_type == 'domestic':
                    # The requirements around the entity domestic are not sound, in that there can be multiple
                    # domestic units attached to an entity yet defining a domestic unit will can update the
                    # entity's domestic unit
                    entity.domestic_jurisdiction_id = unit.jurisdiction_id
                    return

    @api.onchange('country_id')
    def _onchange_country_id(self):
        res = {'domain': {'jurisdiction_id': []}}
        if self.country_id:
            res['domain']['jurisdiction_id'] = [('country_id', '=', self.country_id.id)]
        return res

    # @api.onchange('name')
    # def _onchange_name(self):
    #     if model_instance_with_name_exists(self, self._name, self.name):
    #         return {
    #             'value': {},
    #             'warning': {
    #                 'title': ENTITY_EXISTS_TITLE,
    #                 'message': ENTITY_EXISTS_MSG
    #             }
    #         }

    def _check_for_existing_unit(self, jurisdiction_id, product_name):
        if 'Formation' in product_name or 'Qualification' in product_name:
            entity_units = self.unit_ids
            for unit in entity_units:
                if unit.jurisdiction_id.name == jurisdiction_id.name:
                    return False
        return True

    @api.depends('unit_ids')
    def _compute_is_domestic_defined(self):
        for record in self:
            record.is_domestic_defined = record.domestic_jurisdiction_id or record._check_for_existing_domestic_unit()

    def _check_for_existing_domestic_unit(self):
        for unit in self.unit_ids:
            if unit.filing_type == 'domestic':
                return True
        return False

    def action_save_from_quote_view(self):
        sale_order_id = self._context['active_id']
        sale_order = self.env['sale.order'].browse([sale_order_id])
        if self._context['is_confirm']:
            sale_order._complete_confirm()

    def _is_pending(self):
        return self.status == 'pending'

    def _is_new(self):
        return self.status == 'transient'

    def _set_active(self):
        self.update({'status': 'active'})

    def _set_cancelled(self):
        self.update({'status': 'cancelled'})

    def _set_pending(self):
        self.update({'status': 'pending'})

    def _update_ein(self, ein_number):
        self.update({'fein': ein_number})

    def _populate_email(self):
        account = self.account_id
        primary_contact = self.env['res.partner'].search(
            [('parent_id', '=', account.id), ('category_id.name', 'ilike', 'primary'), ('cgs_type', '=', 'contact')])
        if primary_contact:
            if len(primary_contact) > 1:
                self.email_address = primary_contact[0].email
            else:
                self.email_address = primary_contact.email

    def _get_domestic_unit(self):
        for unit_id in self.unit_ids:
            if unit_id.jurisdiction_id == self.domestic_jurisdiction_id:
                return unit_id
        return None

    @api.depends('domestic_jurisdiction_id', 'unit_ids.registration_date', 'unit_ids.jurisdiction_id')
    def _compute_date_of_formation(self):
        for entity in self:
            domestic_unit = entity._get_domestic_unit()
            if domestic_unit:
                entity.date_of_formation = domestic_unit.registration_date

    @api.onchange('date_of_formation')
    def _onchange_registration_date(self):
        for entity in self:
            domestic_unit = entity._get_domestic_unit()
            if domestic_unit:
                domestic_unit.registration_date = entity.date_of_formation

    def action_entity_orders(self):
        context = {'search_default_not_cancelled': 1}
        return {
            'name': 'Orders',
            'type': 'ir.actions.act_window',
            'view_type': 'tree',
            'view_mode': 'list,form',
            'res_model': 'sale.order',
            'domain': [('entity_id', '=', self.id)],
            'context': context
        }

    def action_open_governance_selection_modal(self):
        return {
            'type': 'ir.actions.act_window',
            'name': 'Governance Contacts',
            'res_model': 'cgs.entity.governance',
            'view_mode': 'tree',
            'view_id': self.env.ref('cgs_entity.view_cgs_entity_governance_tree').id,
            'target': 'new',
            'domain': [
                ('entity_id', '=', self.id),
                ('order_id', '!=', self.env.context.get('active_id'))
            ],
            'context': {'default_entity_id': self.id, 'default_order_id': self.env.context.get('active_id')},
        }

    def _create_entity_unit(self, jurisdiction_id, status='pending', filing_type='domestic'):
        entity_unit = self.env["cgs.entity.unit"].create({
            'entity_id': self.id,
            'jurisdiction_id': jurisdiction_id,
            'filing_type': filing_type,
            'status': status
        })
        return entity_unit
