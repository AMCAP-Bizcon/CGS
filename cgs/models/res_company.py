from odoo.addons.cgs.const import WWI, CCP, CC, SD, UAG, OTHER, SUBSCRIPTION_AUTO_RENEW_SETTING, \
    SUBSCRIPTION_MANUAL_RENEW_SETTING, MONTHS_SELECTION, MONTH_JAN

from odoo import models, fields, api, Command


class Company(models.Model):
    _inherit = 'res.company'

    business_unit = fields.Selection(
        selection=[(WWI, 'WWI'), (CCP, 'CCNI Partnerships'), (CC, 'Corp Creations'), (SD, 'Sun Docs'), (UAG, 'UAG'), (OTHER, 'Other')], required=True)
    business_unit_code = fields.Char(compute="_compute_business_unit_code")

    terms_url = fields.Char('Terms URL', required=True)

    sub_renewal_default = fields.Selection(
        string='Subscription Auto-Renew Default',
        selection=[SUBSCRIPTION_AUTO_RENEW_SETTING, SUBSCRIPTION_MANUAL_RENEW_SETTING],
        default=SUBSCRIPTION_MANUAL_RENEW_SETTING[0],
        required=True)

    sub_renewal_timing_id = fields.Many2one(
        'subscription.renewal.setting', required=True,
        string='Subscription Renewal Timing Default',
        default=lambda self: self.env.ref('cgs.renewal_timing_yearly', False),
        domain="[('company_id', 'in', [current_company_id, False]),('type', '=', 'renewal_timing')]")

    yearly_renewal_month = fields.Selection(
        string='Yearly Renewal Month',
        selection=MONTHS_SELECTION,
        default=MONTH_JAN[0],
        required=True)

    ar_filing_timing_id = fields.Many2one(
        'subscription.renewal.setting', required=True,
        string='AR Subscription & Filing Timing Default',
        default=lambda self: self.env.ref('cgs.ar_filing_timing_yearly', False),
        domain="[('company_id', 'in', [current_company_id, False]),('type', '=', 'ar_filing_timing')]")

    ar_pre_payment_required_id = fields.Many2one(
        'subscription.renewal.setting', required=True,
        string='AR Prepayment Required',
        default=lambda self: self.env.ref('cgs.ar_prepayment_required_yes', False),
        domain="[('company_id', 'in', [current_company_id, False]),('type', '=', 'ar_prepayment_required')]")

    property_billing_method_id = fields.Many2one('subscription.renewal.setting', store=True,
                                                 string='Billing Method Default', required=True,
                                                 default=lambda self: self.env.ref('cgs.billing_method_cc', False),
                                                 domain="[('company_id', 'in', [current_company_id, False]),('type', 'like', 'billing_method'),('applicable_to_company', '=', True)]")

    ar_response_deadline_id = fields.Many2one('cgs.response.deadline.setting',
                                              store=True,
                                              string='AR Response Deadline Default',
                                              required=True,
                                              default=lambda self: self._get_ar_response_deadline_default(),
                                              domain="[('company_id', 'in', [current_company_id, False]), ('type', '=', 'ar_response_deadline'), ('active', '=', True)]")

    ar_subscription_product = fields.Many2one('cgs.response.deadline.setting',
                                              store=True,
                                              string='AR Subscription Product Default',
                                              required=True,
                                              default=lambda self: self._get_ar_subscription_product_default(),
                                              domain="[('company_id', 'in', [current_company_id, False]), ('type', '=', 'ar_sub_pdt'), ('active', '=', True)]")

    em_platform_id = fields.Many2one(
        'subscription.renewal.setting', required=True, string='Entity Management Platform',
        default=lambda self: self.env.ref('cgs.no_em_platform', False),
        domain="[('company_id', 'in', [current_company_id, False]),('type', '=', 'entity_management_platform')]")

    transactional_billing_method_id = fields.Many2one(
        'subscription.renewal.setting', required=True, string='Billing Method (Transactional)',
        default=lambda self: self.env.ref('cgs.billing_method_manual_invoice', False),
        domain="[('company_id', 'in', [current_company_id, False]),('type', 'like', 'bm_transactional')]")

    renewal_billing_method_id = fields.Many2one(
        'subscription.renewal.setting', required=True, string='Billing Method (Renewals)',
        default=lambda self: self.env.ref('cgs.billing_method_manual_invoice', False),
        domain="[('company_id', 'in', [current_company_id, False]),('type', 'like', 'bm_renewal')]")

    ar_filing_billing_method_id = fields.Many2one(
        'subscription.renewal.setting', required=True, string='Billing Method (AR Filing)',
        default=lambda self: self.env.ref('cgs.billing_method_manual_invoice', False),
        domain="[('company_id', 'in', [current_company_id, False]),('type', 'like', 'bm_ar_filing')]")

    sop_billing_method_id = fields.Many2one(
        'subscription.renewal.setting', required=True, string='Billing Method (SOPs)',
        default=lambda self: self.env.ref('cgs.billing_method_manual_invoice', False),
        domain="[('company_id', 'in', [current_company_id, False]),('type', 'like', 'bm_sop')]")

    renewal_proforma_required_id = fields.Many2one(
        'subscription.renewal.setting', required=True, string='Proforma for Renewals',
        default=lambda self: self.env.ref('cgs.renewal_proforma_required_no', False),
        domain="[('company_id', 'in', [current_company_id, False]),('type', '=', 'renewal_proforma_required')]")
    default_renewal_email_enabled = fields.Boolean(
        string="Subscription Renewals Email Enabled",
        help="Enable or Disable communication emails for subscription renewals."
    )
    billing_in_arrears_frequency_id = fields.Many2one(
        'subscription.renewal.setting', required=True,
        default=lambda self: self.env.ref('cgs.billing_in_arrears_frequency_monthly', False),
        domain="[('company_id', 'in', [current_company_id, False]),('type', 'like', 'billing_freq')]")

    sop_cover_sheet_required_id = fields.Many2one(
        'cgs.sop.gov.docs.setting', required=True, string='Cover Sheet',
        default=lambda self: self.env.ref('cgs.cover_sheet_yes', False),
        domain="[('company_id', 'in', [current_company_id, False]),('type', '=', 'sop_cover_sheet')]")

    sop_from_name_id = fields.Many2one(
        'cgs.sop.gov.docs.setting', required=True, string='SOP "From" Name',
        default=lambda self: self.env.ref('cgs.sop_from_name_team', False),
        domain="[('company_id', 'in', [current_company_id, False]),('type', '=', 'sop_from_name')]")

    sop_from_email_id = fields.Many2one(
        'cgs.sop.gov.docs.setting', required=True, string='SOP "From" Email Address',
        default=lambda self: self.env.ref('cgs.sop_from_email_team', False),
        domain="[('company_id', 'in', [current_company_id, False]),('type', '=', 'sop_from_email')]")

    gov_from_name_id = fields.Many2one(
        'cgs.sop.gov.docs.setting', required=True, string='Gov Docs "From" Name',
        default=lambda self: self.env.ref('cgs.gov_from_name_team', False),
        domain="[('company_id', 'in', [current_company_id, False]),('type', '=', 'gov_from_name')]")

    gov_from_email_id = fields.Many2one(
        'cgs.sop.gov.docs.setting', required=True, string='Gov Docs "From" Email Address',
        default=lambda self: self.env.ref('cgs.gov_from_email_team', False),
        domain="[('company_id', 'in', [current_company_id, False]),('type', '=', 'gov_from_email')]")

    default_from_name_id = fields.Many2one(
        'cgs.branding.setting', required=True, string='Default "From" Name',
        default=lambda self: self.env.ref('cgs.branding_from_name_corporate_creations', False),
        domain="[('company_id', 'in', [current_company_id, False]),('type', 'like', 'from_name')]")

    default_from_email_id = fields.Many2one(
        'cgs.branding.setting', required=True, string='Default "From" Email',
        default=lambda self: self.env.ref('cgs.branding_from_email_contactus', False),
        domain="[('company_id', 'in', [current_company_id, False]),('type', 'like', 'from_email')]")

    header_color = fields.Char(default="#93186C,0.99", required=True)
    # TODO: Do we need to allow a logo as large as 1920x1920?
    header_logo = fields.Image(max_width=1920, max_height=1920)

    brand_signature_line_id = fields.Many2one(
        'cgs.branding.setting', required=True,
        default=lambda self: self.env.ref('cgs.branding_signature_corporate_creations', False),
        domain="[('company_id', 'in', [current_company_id, False]),('type', 'like', 'signature_line')]")

    cta_button_color = fields.Char(default="#93186C,0.99", required=True, string="CTA Button Color")

    co_branded_id = fields.Many2one(
        'cgs.branding.setting', required=True, string='Brand Co-branded',
        default=lambda self: self.env.ref('cgs.branding_not_co_branded', False),
        domain="[('company_id', 'in', [current_company_id, False]),('type', 'like', 'is_co_branded')]")

    web_help_url_id = fields.Many2one(
        'cgs.branding.setting', required=True, string='Web Help URL',
        default=lambda self: self.env.ref('cgs.branding_url_corporate_creations', False),
        domain="[('company_id', 'in', [current_company_id, False]),('type', 'like', 'web_help_url')]")
    
    invoice_help_email_id = fields.Many2one(
        'cgs.branding.setting',
        string="Invoice Help Email",
        domain=[('type', '=', 'invoice_help_email'), ('value', '!=', 'inherit_parent_setting')]
    )

    def _get_ar_response_deadline_default(self):
        domain = [('company_id', 'in', [self.id, False]),
                  ('value', '=', '10_business_days'),
                  ('type', '=', 'ar_response_deadline')]
        default = self.env['cgs.response.deadline.setting'].search(domain, limit=1)
        return default

    def _get_ar_subscription_product_default(self):
        return self.env.ref("cgs.ar_sub_pdt_fs_opt_in", raise_if_not_found=False)

    @property
    def business_unit_code_map(self):
        return {WWI: "US_WWI", SD: "US_SD", CC: "US_CC"}

    @api.depends("business_unit")
    def _compute_business_unit_code(self):
        bc_map = self.business_unit_code_map
        for record in self:
            record.business_unit_code = bc_map.get(record.business_unit, record.business_unit.upper())


    # https://corpcreations.atlassian.net/browse/GLXY-1338
    # This must run before other module overrides of the same method, such as stock module, otherwise an
    # an incorrect partner_id will result in multi-company validation failing.
    # Per https://www.odoo.com/it_IT/forum/assistenza-1/modules-order-of-dependencies-159563 there is no good way
    # to guarantee order of modules other than adding a dependency. In testing, custom modules do seem to have precedence
    # over odoo addons, however if other modules override this method and cause a conflict, they should be added
    # to the module manifest dependencies.
    @api.model
    def create(self, vals):
        if not vals.get('favicon'):
            vals['favicon'] = self._get_default_favicon()
        if not vals.get('name') or vals.get('partner_id'):
            self.clear_caches()
            return super(Company, self).create(vals)
        partner = self.env['res.partner'].create({
            'name': vals['name'],
            'is_company': True,
            'image_1920': vals.get('logo'),
            'email': vals.get('email'),
            'phone': vals.get('phone'),
            'website': vals.get('website'),
            'vat': vals.get('vat'),
            'country_id': vals.get('country_id'),
            'company_id': None,
        })
        # compute stored fields, for example address dependent fields
        partner.flush()
        vals['partner_id'] = partner.id
        self.clear_caches()
        company = super(Company, self).create(vals)
        # Update partner with company_id of company created in previous line
        partner.write({'company_id': company.id})
        # The write is made on the user to set it automatically in the multi company group.
        self.env.user.write({'company_ids': [Command.link(company.id)]})

        # Make sure that the selected currency is enabled
        if vals.get('currency_id'):
            currency = self.env['res.currency'].browse(vals['currency_id'])
            if not currency.active:
                currency.write({'active': True})

        return company

    def _is_wwi(self):
        return self.business_unit == 'wwi'

    def _is_sun_docs(self):
        return self.business_unit == 'sun_docs'
