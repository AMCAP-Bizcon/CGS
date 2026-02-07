import re

from odoo import models, fields, api, Command
from datetime import date
from odoo.addons.cgs.const import CRITERIA_ACCOUNT, \
    CRITERIA_PAID_REFERRER, \
    SEARCHABLE_PARTNER_FIELDS, \
    INACTIVE_PARTNER_WARNING, \
    INACTIVE_PARTNER_WARNING_TITLE, \
    show_pop_up, \
    SUFFIX_SELECTIONS, \
    ACCOUNT_DUPLICATION_WARNING, \
    VALIDATION_REGEX_PHONE
from odoo.exceptions import ValidationError


class Partner(models.Model):
    _inherit = 'res.partner'
    _check_company_auto = True

    # ------Branding settings fields------ #
    default_from_name_id = fields.Many2one(
        'cgs.branding.setting', string='Default "From" Name',
        default=lambda self: self.env.ref('cgs.branding_inherit', False),
        domain=lambda self: self._get_property_domain('from_name', True))

    implied_default_from_name_id = fields.Many2one(
        'cgs.branding.setting', recursive=True,
        compute='_compute_implied_default_from_name_id')

    default_from_email_id = fields.Many2one(
        'cgs.branding.setting', string='Default "From" Email',
        default=lambda self: self.env.ref('cgs.branding_inherit', False),
        domain=lambda self: self._get_property_domain('from_email', True))

    implied_default_from_email_id = fields.Many2one(
        'cgs.branding.setting', recursive=True,
        compute='_compute_implied_default_from_email_id')

    header_color_inherited = fields.Boolean(default=True)

    header_color_custom = fields.Char()

    header_color = fields.Char(compute='_compute_header_color',
                               inverse='_inverse_header_color',
                               recursive=True)

    secondary_logo = fields.Image("Image", max_width=1920, max_height=1920)

    brand_signature_line_id = fields.Many2one(
        'cgs.branding.setting', string='Brand Signature Line',
        default=lambda self: self.env.ref('cgs.branding_inherit', False),
        domain=lambda self: self._get_property_domain('signature_line', True))

    implied_brand_signature_line_id = fields.Many2one(
        'cgs.branding.setting', recursive=True,
        compute='_compute_implied_brand_signature_line_id')

    co_branded_id = fields.Many2one(
        'cgs.branding.setting', string='Brand Co-branded',
        default=lambda self: self.env.ref('cgs.branding_inherit', False),
        domain=lambda self: self._get_property_domain('is_co_branded', True))

    implied_co_branded_id = fields.Many2one(
        'cgs.branding.setting', recursive=True,
        compute='_compute_implied_co_branded_id')

    cta_button_color_inherited = fields.Boolean(default=True)

    cta_button_color_custom = fields.Char()

    cta_button_color = fields.Char(compute='_compute_cta_button_color',
                                   inverse='_inverse_cta_button_color',
                                   recursive=True,
                                   string="CTA Button Color")

    web_help_url_id = fields.Many2one(
        'cgs.branding.setting', string='Web Help URL',
        default=lambda self: self.env.ref('cgs.branding_inherit', False),
        domain=lambda self: self._get_property_domain('web_help_url', True))

    implied_web_help_url_id = fields.Many2one(
        'cgs.branding.setting', recursive=True,
        domain=lambda self: self._get_property_domain('web_help_url'),
        compute='_compute_implied_web_help_url_id')
    
    invoice_help_email_id = fields.Many2one(
        'cgs.branding.setting',
        string='Invoice Help Email',
        default=lambda self: self.env.ref('cgs.branding_inherit', False),
        domain=lambda self: self._get_property_domain('invoice_help_email', True)   
    )

    implied_invoice_help_email_id = fields.Many2one(
        'cgs.branding.setting',
        recursive=True,
        compute='_compute_implied_invoice_help_email_id'
    )

    def _check_partner(self, email, cgs_type, parent_id=None):
        # adding the email check as bugfix for critical issue where new accounts can't be created manually
        # email address is not available in the main account form so this validation will always fail when using
        # UI vs api
        if email:
            if cgs_type == 'contact' or cgs_type == 'account':
                search_domain = [
                    ('email', '=', email),
                    ('cgs_type', '=', cgs_type),
                ]

                if parent_id is not None:
                    search_domain.append(('parent_id', '=', parent_id))

                existing_account = self.env['res.partner'].search(search_domain, limit=1)
                if existing_account:
                    raise ValidationError(ACCOUNT_DUPLICATION_WARNING)

    # Combination of name + address must be unique.
    @api.constrains('name', 'street', 'street2', 'city', 'zip', 'state_id', 'country_id')
    def _check_name(self):
        # removing check for ccni_partnerships
        if self.company_id._is_wwi():
            for record in self:
                if record.cgs_type == 'account':
                    name = record.name.strip()
                    existing_account_with_same_addr = self.env['res.partner'].search(
                        [
                            ('name', '=', name),
                            ('street', '=', record.street),
                            ('street2', '=', record.street2),
                            ('city', '=', record.city),
                            ('zip', '=', record.zip),
                            ('state_id', '=', record.state_id.id),
                            ('country_id', '=', record.country_id.id),
                            ('id', '!=', record.id),
                            ('cgs_type', '=', 'account')
                        ],
                        limit=1
                    )
                    if existing_account_with_same_addr:
                        raise ValidationError(ACCOUNT_DUPLICATION_WARNING)

    size = fields.Selection(string="Type", required=True, tracking=True, selection=[
        ('entrepreneur', 'Entrepreneur'),
        ('cpa_firm', 'CPA Firm'),
        ('law_firm', 'Law Firm'),
        ('small', 'Small (Less than $250M)'),
        ('medium', 'Medium ($250M - $1B)'),
        ('large', 'Large (Greater than $1B)'),
        ('service_provider', 'Service Provider'),
        ('paid_referrer', 'Paid Referrer'),
        ('non_profit', 'Non-Profit')]
    )

    # https://en.wikipedia.org/wiki/Suffix_(name)
    suffix = fields.Selection(
        string="Suffix",
        required=False,
        selection=SUFFIX_SELECTIONS
    )
    first_name = fields.Char(tracking=True)
    last_name = fields.Char(tracking=True)
    legacy_id = fields.Char(string="Legacy ID")

    category_id = fields.Many2many(string="Type")

    category_name = fields.Char(related='category_id.name', store=False)

    # This field is used for fields that should display but not allow selection
    default_field = fields.Selection(string="Invoice Template", required=True, selection=[
        ('default', 'Default'),
    ], default='default')

    lead_source = fields.Char(tracking=True)

    # overide pricelist to define default
    # property_product_pricelist = fields.Many2one('product.pricelist', required=True,
    #     default=lambda self: self.env['product.pricelist'].search([('name','ilike','wwi')]))


    # default to US
    country_id = fields.Many2one('res.country', tracking=True,
                                 default=lambda self: self.env['res.country'].browse([(233)]))

    company_id = fields.Many2one('res.company', 'Company', required=False, tracking=True, index=True,
                                 default=lambda self: self.env.company.id)

    business_unit = fields.Selection(related='company_id.business_unit')

    user_id = fields.Many2one(
        'res.users', string='Account Manager', tracking=True, check_company=True,
        domain=lambda self: self._get_partner_account_manager_domain()
    )

    cc_available_on_contact = fields.Boolean(compute='_compute_cc_available_on_contact', default=False, store=False)
    available_for_auto_charge = fields.Boolean(compute='_compute_available_for_auto_charge', default=False, store=False)

    contract_date = fields.Date(string="Contract Date")
    term_length = fields.Integer(string="Term Length (Years)")

    def _compute_cc_available_on_contact(self):
        for record in self:
            record.cc_available_on_contact = bool(record.payment_token_ids)

    def _compute_available_for_auto_charge(self):
        for record in self:
            record.available_for_auto_charge = False
            # Check if payment token exist on account
            if record.payment_token_ids:
                record.available_for_auto_charge = True
            else:
                account_contacts = record.child_ids.filtered(lambda c: c.cgs_type == 'contact')
                for contact in account_contacts:
                    if contact.payment_token_ids:
                        record.available_for_auto_charge = True
                        break

    def _get_partner_account_manager_domain(self):
        allowed_company_ids = self.env.company.ids
        return ['&', ('groups_id.name', 'in', ['Account Manager']),
                '|',
                ('company_id', 'in', allowed_company_ids),
                ('company_id', '=', False)]

    parent_id = fields.Many2one('res.partner', string='Account', tracking=True, index=True,
                                domain=CRITERIA_ACCOUNT)

    paid_referrer_ids = fields.Many2many(comodel_name='res.partner',
                                         relation='cgs_account_paid_referrer_rel',
                                         column1='account_id', column2='paid_referrer_id',
                                         domain=CRITERIA_PAID_REFERRER)

    is_advanced_readonly = fields.Boolean(compute='_compute_is_advanced_readonly')

    is_state_required = fields.Boolean(compute='_compute_is_state_required')

    notes = fields.Text()

    number = fields.Char(copy=False, readonly=True, string='Account Number')

    email = fields.Char(copy=False)

    filtered_order_count = fields.Integer(compute='_compute_filtered_order_count', string='Order Count')

    credit_amount_lines = fields.Monetary(compute='_compute_credit_lines', string='Credit Lines')
    credit_account_move_ids = fields.One2many('account.move', compute='_compute_credit_lines')

    auto_enroll_ar = fields.Boolean(default=False, string="AR Subscription Auto Enrollment")

    # [GALAXY-1145] Field added just to show the account contacts in the detail view.
    contact_ids = fields.One2many('res.partner', 'parent_id', domain=[('cgs_type', '=', 'contact')], copy=False)

    cpu_approved = fields.Selection(
        selection=[('yes', 'Yes'), ('no', 'No')],
        default='no',
        required=True,
        string="CPU Approved"
    )
    vendor_fusion_id = fields.Char(string='Vendor Fusion ID')
    vendor_legal_name = fields.Char(string='Vendor Legal Name')
    vendor_dba = fields.Char(string='Vendor DBA', size=100)

    is_user_vendor_manager = fields.Boolean(
        compute="_compute_is_user_vendor_manager",
        string="Is User Vendor Manager"
    )

    is_admin_user = fields.Boolean(compute='_compute_is_admin_user')

    last_reviewed_date = fields.Date(string="Last Reviewed Date", default=None, store=True, tracking=True)

    last_reviewed_by = fields.Char(string="Last Reviewed By", default=None, store=True, tracking=True)

    @api.depends(
        'invoice_help_email_id',
        'parent_id.implied_invoice_help_email_id',
        'company_id'
    )
    def _compute_implied_invoice_help_email_id(self):
        self._property_compute(
            "implied_invoice_help_email_id",  # implied field name
            "invoice_help_email_id",          # direct field
            "invoice_help_email_id"           # property field
        )

    def _compute_is_admin_user(self):
        for record in self:
            record.is_admin_user = self.env.user.has_group('base.group_system')

    @api.onchange('cgs_type')
    def _compute_is_user_vendor_manager(self):
        for record in self:
            record.is_user_vendor_manager = self.env.user.has_group('cgs_account.cgs_vendor_manager')

    def _build_credit_domain(self):
        """Extracted: build search domain for unallocated cash lines of a partner."""
        commercial_partner = self.commercial_partner_id
        account_types = self.env.ref('account.data_account_type_receivable')
        account_types += self.env.ref('account.data_account_type_payable')
        return [
            ("move_id.state", "=", "posted"),
            ("reconciled", "=", False),
            ("amount_residual", "!=", 0),
            ("move_id.commercial_partner_id", "=", commercial_partner.ids),
            ("account_id.user_type_id", "in", account_types.ids),
        ]

    def _compute_credit_lines(self):
        for record in self:
            domain = record._build_credit_domain()
            credit_line_ids = self.env['account.move.line'].search(domain)
            record.credit_account_move_ids = credit_line_ids.mapped('move_id')
            record.credit_amount_lines = sum([x.amount_residual for x in credit_line_ids])

    def action_account_credits(self):
        action = self.env.ref("account.action_account_moves_all_tree").read()[0]
        action["domain"] = [
            ("move_id.commercial_partner_id", "=", self.commercial_partner_id.ids),
            ("account_id", "in", self.property_account_receivable_id.ids),
        ]
        action["context"] = {
            'search_default_unreconciled': 1,
            'search_default_posted': 1,
        }
        return action

    def _compute_filtered_order_count(self):
        for record in self:
            record.filtered_order_count = self.env['sale.order'].search_count(
                [('ordered_for_id', '=', record.id), ('state', '!=', 'cancel')])

    def _get_next_number(self):
        seq = self.env['ir.sequence'].next_by_code('res.partner')
        return seq

    def _get_primary_contacts(self):
        return self.search(
            [('parent_id', '=', self.id), ('category_id.name', 'ilike', 'primary'), ('cgs_type', '=', 'contact')])

    def _get_billing_contacts(self):
        return self.search(
            [('parent_id', '=', self.id), ('category_id.name', 'ilike', 'billing'), ('cgs_type', '=', 'contact')])

    def _is_primary(self):
        primary_tag = self.category_id.filtered(lambda c: c.name == 'Primary')
        return bool(primary_tag)

    def _check_primary(self):
        """Validate that at least one contact in the recordset has the Primary tag."""
        if self:
            primary = self.filtered(lambda c: c._is_primary())
            if not primary:
                raise ValidationError(
                    "Each account must have a primary contact, whether it has one or multiple contacts. "
                    "Please assign the 'Primary' tag to a contact before saving."
                )

    # Primary contact validation requires two separate methods because:
    # - On create/update: check ALL contacts including self (self IS in contact_ids after save)
    # - On delete: EXCLUDE self (self is still in contact_ids but being deleted)
    # A single combined method with (contact_ids - self) would skip validation when
    # creating the first contact, as the subtraction results in an empty recordset.

    @api.constrains("parent_id", "category_id", "cgs_type")
    def _check_primary_on_save(self):
        """Validate primary contact exists on create/update."""
        for parent in self.filtered(lambda r: r.cgs_type == "contact").parent_id:
            parent.contact_ids._check_primary()

    @api.ondelete(at_uninstall=False)
    def _check_primary_on_delete(self):
        """Validate primary contact exists after delete (excludes self)."""
        for parent in self.filtered(lambda r: r.cgs_type == "contact").parent_id:
            (parent.contact_ids - self)._check_primary()

    def _prepare_partner_values(self, vals_list):
        for vals in vals_list:
            cgs_type = vals.get('cgs_type', self.env.context.get('default_cgs_type'))
            email = vals.get('email')
            parent_id = vals.get('parent_id')

            self._check_partner(email, cgs_type, parent_id=parent_id)
            # Importing accounts and omit the cgs_type column, we assume account numbers need to be generated
            is_account = (cgs_type == 'account')

            # Generate account number if missing to ensure consistency across manual creation and imports
            if is_account and not vals.get('number'):
                vals['number'] = self._get_next_number()

            account_id = self._context.get('default_account_id')
            if account_id:
                # This is a workaround to avoid setting the parent id of the resulting mail_message record
                # to be the parent id of res_partner record, if set through default context value
                # see https://github.com/odoo/odoo/issues/31777 for more info, we could also use a "clean" context
                # after the res.partner record is created, but it is hard to know if other side effects would result
                vals['parent_id'] = account_id
        return vals_list


    @api.model_create_multi
    def create(self, vals_list):
        vals_list = self._prepare_partner_values(vals_list)
        res = super(Partner, self).create(vals_list)
        for rec in res:
            if rec.cgs_type == 'appointee':
                rec.display_name = rec.name
        return res

    @api.onchange('parent_id')
    def onchange_parent_id(self):
        if self.cgs_type == 'appointee':
            #this will overide the address defaulting which is not appopriate for appointees
            self.type = 'other'
        if self._partner_address_mutated():
            return {}
        return super(Partner, self).onchange_parent_id()

    def _partner_address_mutated(self):
        return bool(self.street or self.street2 or self.city or self.zip)

    @api.onchange('id')
    def _compute_is_advanced_readonly(self):
        for account in self:
            account.is_advanced_readonly = not (self.env.user.has_group('base.group_system') or self.env.user.has_group(
                'cgs.cgs_pricing_manager'))

    @api.onchange('first_name', 'last_name')
    def _onchange_first_last_name(self):
        if not self.is_company:
            if self.first_name:
                self.name = self.first_name
            if self.last_name:
                self.name = self.name + " " + self.last_name

    def _compute_is_state_required(self):
        self.is_state_required = False
        # The below code can be used to make states conditionally required if countries do not exist.  For now it was
        # determined that state should never be required on account forms
        # self.is_state_required = True
        # if self.cgs_type == 'account':
        #     if self.env['res.country.state'].search_count([('country_id', '=', self.country_id.id)]) == 0:
        #         self.is_state_required = False

    @api.onchange('country_id')
    def _onchange_country(self):
        self._compute_is_state_required()

    @api.onchange('state_id', 'country_id')
    def _onchange_state_country(self):
        if not self.property_product_pricelist:
            # search automatically filtered by company due to _check_company_auto on class
            self.property_product_pricelist = self.env['product.pricelist'].search([], order='sequence asc', limit=1)

    # Phone number is not required.
    # Phone number must be 10-30 characters.
    # Phone number can containe only digits, spaces, and the following characters: '+ext().-'
    def _handle_phone_validation(self, phone):
        if phone:
            valid_phone = re.search(VALIDATION_REGEX_PHONE, phone) is None
            if not valid_phone:
                raise ValidationError("Please enter a valid phone number.")
            elif not 10 <= len(phone) <= 30:
                raise ValidationError("Phone number must be 10 to 30 characters.")

    @api.constrains('phone', 'mobile')
    def _check_phone_format(self):
        for record in self:
            self._handle_phone_validation(record.phone)
            self._handle_phone_validation(record.mobile)

        # TODO- Odoo uses the same python library for phone parsing, invalid numbers are interrogated but not raised
        # to the user ideally this would be solved via Odoo's module would raise a validation error rather than this
        # validation code below
        # for record in self:
        #     if record.phone:
        #         try:
        #             phone_parsed = phonenumbers.parse(record.phone, record.country_id.code)
        #             if phonenumbers.is_valid_number(phone_parsed):
        #                 formatted = phonenumbers.format_number(phone_parsed, phonenumbers.PhoneNumberFormat.NATIONAL)
        #                 if not formatted == record.phone:
        #                     record.phone = phonenumbers.format_number(phone_parsed,
        #                                                               phonenumbers.PhoneNumberFormat.NATIONAL)
        #             else:
        #                 raise ValidationError("Please enter a valid ten digit phone number.")
        #         except phonenumbers.phonenumberutil.NumberParseException as e:
        #             raise ValidationError("Please enter a valid ten digit phone number.")
        #     if record.mobile:
        #         try:
        #             phone_parsed = phonenumbers.parse(record.mobile, record.country_id.code)
        #             if phonenumbers.is_valid_number(phone_parsed):
        #                 formatted = phonenumbers.format_number(phone_parsed, phonenumbers.PhoneNumberFormat.NATIONAL)
        #                 if not formatted == record.mobile:
        #                     record.mobile = phonenumbers.format_number(phone_parsed,
        #                                                                phonenumbers.PhoneNumberFormat.NATIONAL)
        #             else:
        #                 raise ValidationError("Please enter a valid ten digit mobile number.")
        #         except phonenumbers.phonenumberutil.NumberParseException as e:
        #             raise ValidationError("Please enter a valid ten digit mobile number.")

    def action_create_quote(self):
        # partner id should be a contact I believe, refer to cgs.sale_order.partner_id domain
        # ordered for id should be an account
        if self.active:
            if self.cgs_type == 'account':
                if self.child_ids:
                    default_contact = self.child_ids[0].id
                    return {
                        'name': 'Create Quote',
                        'view_mode': 'form',
                        'view_id': False,
                        'view_type': 'form',
                        'res_model': 'sale.order',
                        'type': 'ir.actions.act_window',
                        'target': 'self',
                        'context': {
                            'default_ordered_for_id': self.id,
                            'default_partner_id': default_contact,
                            'default_partner_invoice_ids': [default_contact],
                            'default_partner_shipping_ids': [default_contact]
                        }
                    }
                else:
                    return {
                        'name': 'Create Quote',
                        'view_mode': 'form',
                        'view_id': False,
                        'view_type': 'form',
                        'res_model': 'sale.order',
                        'type': 'ir.actions.act_window',
                        'target': 'self',
                        'context': {
                            'default_ordered_for_id': self.id,
                        }
                    }
            elif self.cgs_type == 'contact':
                return {
                    'name': 'Create Quote',
                    'view_mode': 'form',
                    'view_id': False,
                    'view_type': 'form',
                    'res_model': 'sale.order',
                    'type': 'ir.actions.act_window',
                    'target': 'self',
                    'context': {
                        'default_partner_id': self.id,
                        'default_ordered_for_id': self.parent_id.id,
                        'default_partner_invoice_ids': [self.id],
                        'default_partner_shipping_ids': [self.id]
                    }
                }
        else:
            return show_pop_up(
                self,
                INACTIVE_PARTNER_WARNING_TITLE,
                INACTIVE_PARTNER_WARNING + self.cgs_type.capitalize() + '.'
            )

    def _compute_sale_order_count(self):
        for record in self:
            record.sale_order_count = self.env['sale.order'].search_count([('ordered_for_id', '=', record.id)])

    def _get_contact_name(self, partner, name):
        # Overriding this method to prevent parent name from being prepended to record's name in some contexts
        if partner.cgs_type == 'appointee' or self.cgs_type == 'owner':
            return partner.name
        else:
            return super(Partner, self)._get_contact_name(partner, name)

    @api.model
    def fields_get(self, fields=None, attributes=None):
        fields_dict = super(Partner, self).fields_get(fields, attributes)
        context = self.env.context
        if 'cgs_type' in context and context.get('cgs_type') == 'vendor':
            additional_fields = ['name', 'street', 'street2', 'state_id', 'zip', 'country_id']
            SEARCHABLE_PARTNER_FIELDS.extend(additional_fields)
        if context.get('default_cgs_type') in ['account', 'contact']:
            extra_fields = ['legacy_id']
            SEARCHABLE_PARTNER_FIELDS.extend(extra_fields)
        for key, val in fields_dict.items():
            # we don't know at this stage whether we are loading the contact
            # list view or the account list view, so we must allow fields that
            # are present in BOTH list views (present in res partner), otherwise the
            # user wont be able to filter for stuff like mobile phone or email in the contact view
            if key not in SEARCHABLE_PARTNER_FIELDS:
                val['searchable'] = False
        return fields_dict

    @api.model
    def _create_partner_sequence(self, ir_seq_company_name, ir_seq_name, ir_seq_prefix):
        new_company_id = self.env['res.company'].search([('name', '=', ir_seq_company_name)]).id
        self.env['ir.sequence'].create({
            'name': ir_seq_name,
            'code': 'res.partner',
            'prefix': ir_seq_prefix,
            'padding': 4,
            'number_increment': 1,
            'company_id': new_company_id,
        })

    def write(self, vals):
        for record in self:
            if record.cgs_type == 'address' or record._context.get('is_ra'):

                # Get updated values from 'vals' or fallback to current record's value
                street = vals.get('street', record.street) or ''
                street2 = vals.get('street2', record.street2) or ''
                city = vals.get('city', record.city) or ''
                zip_code = vals.get('zip', record.zip) or ''

                # Get state and country objects from their IDs
                state = record.env['res.country.state'].browse(vals.get('state_id', record.state_id.id))
                country = record.env['res.country'].browse(vals.get('country_id', record.country_id.id))

                # Generate the display name using 'join'
                display_name_parts = [street, street2, city, zip_code, state.code or '', country.code or '']
                display_name = ' '.join(display_name_parts).strip()

                # Update the fields and call the parent write() method
                vals.update({
                    'street': street,
                    'street2': street2,
                    'city': city,
                    'zip': zip_code,
                    'state_id': state.id,
                    'country_id': country.id,
                    'display_name': display_name,
                })

                super(Partner, record).write(vals)
                if 'name' in vals:
                    record.write({'display_name': display_name})
        result = super(Partner, self).write(vals)
        return result

    def get_account_renewal_settings(self, account_dictionary, settings=None):
        # TODO: use inherited_billing_method and inherited_sub_renewal_default to reduce code duplication
        if self.id in account_dictionary:
            return account_dictionary.get(self.id)
        inherit = 'inherit_parent_setting'
        if settings is None:
            settings = {'sub_renewal_default': inherit, 'billing_method': inherit}
        if (settings['sub_renewal_default'] != inherit and settings['billing_method'] != inherit):
            return settings
        if settings['sub_renewal_default'] == inherit:
            settings['sub_renewal_default'] = self.sub_renewal_default
        if settings['billing_method'] == inherit:
            billing_method = self.with_company(self.company_id).property_billing_method_id
            if billing_method and billing_method.value:
                settings['billing_method'] = billing_method.value
        if not self.parent_id:
            if settings['sub_renewal_default'] == inherit:
                settings['sub_renewal_default'] = self.company_id.sub_renewal_default
            if settings['billing_method'] == inherit:
                billing_method = self.company_id.property_billing_method_id
                if billing_method and billing_method.value:
                    settings['billing_method'] = billing_method.value
        else:
            settings = self.parent_id.get_account_renewal_settings(account_dictionary, settings)
        account_dictionary[self.id] = settings
        return settings

    def action_mark_as_reviewed(self):
        self.last_reviewed_date = fields.Date.context_today(self)
        self.last_reviewed_by = self.env.user.name

    @api.depends('default_from_name_id', 'parent_id.implied_default_from_name_id', 'company_id')
    def _compute_implied_default_from_name_id(self):
        self._property_compute(
            "implied_default_from_name_id",
            "default_from_name_id",
            "default_from_name_id"
        )

    @api.depends('default_from_email_id', 'parent_id.implied_default_from_email_id', 'company_id')
    def _compute_implied_default_from_email_id(self):
        self._property_compute(
            "implied_default_from_email_id",
            "default_from_email_id",
            "default_from_email_id"
        )

    @api.depends('brand_signature_line_id', 'parent_id.implied_brand_signature_line_id', 'company_id')
    def _compute_implied_brand_signature_line_id(self):
        self._property_compute(
            "implied_brand_signature_line_id",
            "brand_signature_line_id",
            "brand_signature_line_id"
        )

    @api.depends('co_branded_id', 'parent_id.implied_co_branded_id', 'company_id')
    def _compute_implied_co_branded_id(self):
        self._property_compute(
            "implied_co_branded_id",
            "co_branded_id",
            "co_branded_id"
        )

    @api.depends('web_help_url_id', 'parent_id.implied_web_help_url_id', 'company_id')
    def _compute_implied_web_help_url_id(self):
        self._property_compute(
            "implied_web_help_url_id",
            "web_help_url_id",
            "web_help_url_id"
        )

    def set_default_header_custom_color(self):
        for record in self:
            header_color_custom = record.parent_id.header_color if record.parent_id else record.company_id.header_color
            record.write({
                'header_color_custom': header_color_custom,
                'header_color_inherited': True,
            })

    @api.depends('company_id', 'parent_id') # without api.depends, it is not getting triggered while creating a new account
    def _compute_header_color(self):
        for record in self:
            if record.header_color_inherited:
                record.header_color = record.parent_id.header_color if record.parent_id else record.company_id.header_color
            else:
                record.header_color = record.header_color_custom

    def _inverse_header_color(self):
        for record in self:
            inherited_value = record.parent_id.header_color if record.parent_id else record.company_id.header_color
            if inherited_value != record.header_color:
                record.write({
                    'header_color_custom': record.header_color,
                    'header_color_inherited': False,
                })

    def set_default_cta_button_color_custom(self):
        for record in self:
            cta_button_color_custom = record.parent_id.cta_button_color if record.parent_id else record.company_id.cta_button_color
            record.write({
                'cta_button_color_custom': cta_button_color_custom,
                'cta_button_color_inherited': True,
            })

    @api.depends('company_id', 'parent_id') # without api.depends, it is not getting triggered while creating a new account
    def _compute_cta_button_color(self):
        for record in self:
            if record.cta_button_color_inherited:
                record.cta_button_color = record.parent_id.cta_button_color if record.parent_id else record.company_id.cta_button_color
            else:
                record.cta_button_color = record.cta_button_color_custom

    def _inverse_cta_button_color(self):
        for record in self:
            inherited_value = record.parent_id.cta_button_color if record.parent_id else record.company_id.cta_button_color
            if inherited_value != record.cta_button_color:
                record.write({
                    'cta_button_color_custom': record.cta_button_color,
                    'cta_button_color_inherited': False,
                })
