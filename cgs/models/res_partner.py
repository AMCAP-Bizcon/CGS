from odoo import models, fields, api, Command
from odoo.addons.cgs.const import (
    SUBSCRIPTION_AUTO_RENEW_SETTING,
    SUBSCRIPTION_MANUAL_RENEW_SETTING,
    SUBSCRIPTION_INHERIT_PARENT_SETTING,
    MONTHS_SELECTION,
    BILLING_IN_ARREARS_FREQUENCY_SELECTION,
)
from odoo.osv.expression import OR

SUB_RENEWAL_DEFAULT_OPTIONS = [
    SUBSCRIPTION_INHERIT_PARENT_SETTING,
    SUBSCRIPTION_AUTO_RENEW_SETTING,
    SUBSCRIPTION_MANUAL_RENEW_SETTING
]
ACCOUNT_LEVEL_MONTHS_SELECTION = [SUBSCRIPTION_INHERIT_PARENT_SETTING] + MONTHS_SELECTION


class Partner(models.Model):
    _inherit = 'res.partner'

    cgs_type = fields.Selection(string="CGS Type", required=True, tracking=True, selection=[
        ('account', 'Account'),
        ('contact', 'Contact'),
        ('address', 'Address'),
        ('appointee', 'Appointee'),
        ('owner', 'Owner'),
        ('vendor', 'Vendor'),
        ('email', 'Email')
    ])

    sub_renewal_default = fields.Selection(string="Subscription Auto-Renew Default", required=True,
                                           tracking=True, selection=SUB_RENEWAL_DEFAULT_OPTIONS,
                                           default=SUBSCRIPTION_INHERIT_PARENT_SETTING[0])

    implied_sub_renewal_default = fields.Selection(selection=SUB_RENEWAL_DEFAULT_OPTIONS,
                                                   # store=True,
                                                   recursive=True,
                                                   compute='_compute_implied_sub_renewal_default')

    property_billing_method_id = fields.Many2one('subscription.renewal.setting', required=True,
                                                 default=lambda self: self.env.ref('cgs.generic_inherit', False),
                                                 domain=lambda self: self._get_property_domain('billing_method', True))

    implied_billing_method_id = fields.Many2one('subscription.renewal.setting',
                                                # store=True,
                                                recursive=True,
                                                domain=lambda self: self._get_property_domain('billing_method'),
                                                compute='_compute_implied_billing_method_id')

    property_ar_response_deadline_id = fields.Many2one('cgs.response.deadline.setting', required=True,
                                                       default=lambda self: self.env.ref(
                                                           'cgs.response_deadline_inherit', False),
                                                       domain=lambda self: self._get_property_domain(
                                                           'ar_response_deadline', True))

    implied_ar_response_deadline_id = fields.Many2one('cgs.response.deadline.setting',
                                                      # store=True,
                                                      recursive=True,
                                                      domain=lambda self: self._get_property_domain(
                                                          'ar_response_deadline'),
                                                      compute='_compute_implied_ar_response_deadline_id')

    property_ar_subscription_product = fields.Many2one('cgs.response.deadline.setting', required=True,
                                                       default=lambda self: self.env.ref(
                                                           'cgs.response_deadline_inherit', False),
                                                       domain=lambda self: self._get_property_domain('ar_sub_pdt', True))

    implied_ar_subscription_product = fields.Many2one('cgs.response.deadline.setting',
                                                      # store=True,
                                                      recursive=True,
                                                      domain=lambda self: self._get_property_domain('ar_sub_pdt'),
                                                      compute='_compute_implied_ar_subscription_product')

    sub_renewal_timing_id = fields.Many2one('subscription.renewal.setting',
                                         default=lambda self: self.env.ref('cgs.generic_inherit', False),
                                         domain=lambda self: self._get_property_domain('renewal_timing', True))

    implied_sub_renewal_timing = fields.Many2one('subscription.renewal.setting',
                                                 # store=True,
                                                 recursive=True,
                                                 domain=lambda self: self._get_property_domain('renewal_timing'),
                                                 compute='_compute_implied_sub_renewal_timing')

    yearly_renewal_month = fields.Selection(tracking=True, selection=ACCOUNT_LEVEL_MONTHS_SELECTION,
                                            default=SUBSCRIPTION_INHERIT_PARENT_SETTING[0])

    implied_yearly_renewal_month = fields.Selection(selection=MONTHS_SELECTION,
                                                    # store=True,
                                                    recursive=True,
                                                    compute='_compute_implied_yearly_renewal_month')

    ar_filing_timing_id = fields.Many2one('subscription.renewal.setting',
                                          default=lambda self: self.env.ref('cgs.generic_inherit', False),
                                          domain=lambda self: self._get_property_domain('ar_filing_timing', True))

    implied_ar_filing_timing = fields.Many2one('subscription.renewal.setting',
                                               # store=True,
                                               recursive=True,
                                               domain=lambda self: self._get_property_domain('ar_filing_timing'),
                                               compute='_compute_implied_ar_filing_timing')

    ar_pre_payment_required_id = fields.Many2one('subscription.renewal.setting',
                                                 default=lambda self: self.env.ref('cgs.generic_inherit', False),
                                                 domain=lambda self: self._get_property_domain('ar_prepayment_required',
                                                                                               True))

    implied_ar_pre_payment_required = fields.Many2one('subscription.renewal.setting',
                                                      # store=True,
                                                      recursive=True,
                                                      domain=lambda self: self._get_property_domain(
                                                          'ar_prepayment_required'),
                                                      compute='_compute_implied_ar_pre_payment_required')

    em_platform_id = fields.Many2one(
        'subscription.renewal.setting',
        default=lambda self: self.env.ref('cgs.generic_inherit', False),
        domain=lambda self: self._get_property_domain('entity_management_platform', True))

    implied_em_platform_id = fields.Many2one(
        'subscription.renewal.setting', recursive=True,
        domain=lambda self: self._get_property_domain('entity_management_platform'),
        compute='_compute_implied_em_platform_id')

    transactional_billing_method_id = fields.Many2one(
        'subscription.renewal.setting',
        default=lambda self: self.env.ref('cgs.generic_inherit', False),
        domain=lambda self: self._get_property_domain('bm_transactional', True))

    implied_transactional_billing_method_id = fields.Many2one(
        'subscription.renewal.setting', recursive=True,
        domain=lambda self: self._get_property_domain('bm_transactional'),
        compute='_compute_implied_transactional_billing_method_id')

    renewal_billing_method_id = fields.Many2one(
        'subscription.renewal.setting',
        default=lambda self: self.env.ref('cgs.generic_inherit', False),
        domain=lambda self: self._get_property_domain('bm_renewal', True))

    implied_renewal_billing_method_id = fields.Many2one(
        'subscription.renewal.setting', recursive=True,
        domain=lambda self: self._get_property_domain('bm_renewal'),
        compute='_compute_implied_renewal_billing_method_id')

    ar_filing_billing_method_id = fields.Many2one(
        'subscription.renewal.setting',
        default=lambda self: self.env.ref('cgs.generic_inherit', False),
        domain=lambda self: self._get_property_domain('bm_ar_filing', True))

    implied_ar_filing_billing_method_id = fields.Many2one(
        'subscription.renewal.setting', recursive=True,
        domain=lambda self: self._get_property_domain('bm_ar_filing'),
        compute='_compute_implied_ar_filing_billing_method_id')

    sop_billing_method_id = fields.Many2one(
        'subscription.renewal.setting',
        default=lambda self: self.env.ref('cgs.generic_inherit', False),
        domain=lambda self: self._get_property_domain('bm_sop', True))

    implied_sop_billing_method_id = fields.Many2one(
        'subscription.renewal.setting', recursive=True,
        domain=lambda self: self._get_property_domain('bm_sop'),
        compute='_compute_implied_sop_billing_method_id')

    renewal_proforma_required_id = fields.Many2one(
        'subscription.renewal.setting',
        default=lambda self: self.env.ref('cgs.generic_inherit', False),
        domain=lambda self: self._get_property_domain('renewal_proforma_required', True))

    implied_renewal_proforma_required_id = fields.Many2one(
        'subscription.renewal.setting', recursive=True,
        domain=lambda self: self._get_property_domain('renewal_proforma_required'),
        compute='_compute_implied_renewal_proforma_required_id')

    billing_responsible_party_id = fields.Many2one(
        'subscription.renewal.setting',
        default=lambda self: self.env.ref('cgs.generic_inherit', False),
        domain=lambda self: self._get_property_domain('billing_responsible_party', True))

    implied_billing_responsible_party_id = fields.Many2one(
        'subscription.renewal.setting', recursive=True,
        compute='_compute_implied_billing_responsible_party_id')

    root_parent_id = fields.Many2one('res.partner',compute="_compute_root_parent")
    root_parent_name = fields.Char(compute="_compute_root_parent")
    show_sub_account_fields = fields.Boolean(compute="_compute_show_sub_account_fields")
    renewal_email_enabled = fields.Boolean(
        string="Subscription Renewals Email Enabled",
        help="Enable or Disable communication emails for subscription renewals."
    )
    customer_invoice_portal_id = fields.Many2one("cgs.customer.invoice.portal")

    billing_in_arrears_frequency_id = fields.Many2one(
        'subscription.renewal.setting',
        default=lambda self: self.env.ref('cgs.generic_inherit', False),
        domain=lambda self: self._get_property_domain('billing_freq', True))
    implied_billing_in_arrears_frequency_id = fields.Many2one(
        'subscription.renewal.setting', recursive=True,
        domain=lambda self: self._get_property_domain('billing_freq'),
        compute='_compute_implied_billing_in_arrears_frequency_id')

    enrollment_services = fields.Many2many(
        'cgs.enrollment.service',
        string="Enrollment Services"
    )

    vendor_po = fields.Char(string="Vendor PO", tracking=True)

    def default_get(self, fields):
        res = super().default_get(fields)
        if res.get("cgs_type") == "account":
            company = self.env["res.company"].browse(res["company_id"]) if res.get("company_id") else self.env.company
            if not fields or "renewal_email_enabled" in fields:
                res["renewal_email_enabled"] = company.default_renewal_email_enabled
            if not fields or 'enrollment_services' in fields:
                if company.business_unit == 'uag':
                    res['enrollment_services'] = [
                        Command.set([self.env.ref("cgs.cgs_enrollment_service_gems").id])
                    ]
        return res

    def _get_property_domain(self, property_type, include_inherit=False):
        # Implied values won't contain inherit settings again, they will be computed to the original options.
        allowed_types = [property_type, 'inherit'] if include_inherit else [property_type]
        domain = [('company_id', 'in', [self.company_id.id, False]), ('active', '=', True)]
        domain.extend(OR([[('type', 'like', type)] for type in allowed_types]))
        return domain

    def _property_compute(self, implied_field, property_field, company_field=None):
        """ Generic method to compute property value. """
        for record in self:
            if record.cgs_type == 'account':
                new_val = record._get_implied_property(implied_field, property_field, company_field)
            else:
                new_val = False
            record[implied_field] = new_val

    def _get_implied_property(self, implied_field, property_field, company_field=None):
        """ Generic method to get inherited property value. """
        self_property = value = self[property_field]
        if isinstance(self_property, models.BaseModel):
            value = self_property.value
        if value != SUBSCRIPTION_INHERIT_PARENT_SETTING[0]:
            return self_property
        if self.parent_id:
            return self.parent_id[implied_field]
        if company_field:
            return self.company_id[company_field]
        return False

    @api.depends('sub_renewal_default', 'parent_id.implied_sub_renewal_default', 'company_id')
    def _compute_implied_sub_renewal_default(self):
        self._property_compute(
            "implied_sub_renewal_default",
            "sub_renewal_default",
            "sub_renewal_default"
        )

    @api.depends('property_billing_method_id', 'parent_id.implied_billing_method_id', 'company_id')
    def _compute_implied_billing_method_id(self):
        self._property_compute(
            "implied_billing_method_id",
            "property_billing_method_id",
            "property_billing_method_id",
        )

    @api.depends('property_ar_response_deadline_id', 'parent_id.implied_ar_response_deadline_id', 'company_id')
    def _compute_implied_ar_response_deadline_id(self):
        self._property_compute(
            "implied_ar_response_deadline_id",
            "property_ar_response_deadline_id",
            "ar_response_deadline_id"
        )

    @api.depends('property_ar_subscription_product', 'parent_id.implied_ar_subscription_product', 'company_id')
    def _compute_implied_ar_subscription_product(self):
        self._property_compute(
            "implied_ar_subscription_product",
            "property_ar_subscription_product",
            "ar_subscription_product"
        )

    @api.depends('sub_renewal_timing_id', 'parent_id.implied_sub_renewal_timing', 'company_id')
    def _compute_implied_sub_renewal_timing(self):
        self._property_compute(
            "implied_sub_renewal_timing",
            "sub_renewal_timing_id",
            "sub_renewal_timing_id"
        )

    @api.depends('yearly_renewal_month', 'parent_id.implied_yearly_renewal_month', 'company_id')
    def _compute_implied_yearly_renewal_month(self):
        self._property_compute(
            "implied_yearly_renewal_month",
            "yearly_renewal_month",
            "yearly_renewal_month"
        )

    @api.depends('ar_filing_timing_id', 'parent_id.implied_ar_filing_timing', 'company_id')
    def _compute_implied_ar_filing_timing(self):
        self._property_compute(
            "implied_ar_filing_timing",
            "ar_filing_timing_id",
            "ar_filing_timing_id"
        )

    @api.depends('ar_pre_payment_required_id', 'parent_id.implied_ar_pre_payment_required', 'company_id')
    def _compute_implied_ar_pre_payment_required(self):
        self._property_compute(
            "implied_ar_pre_payment_required",
            "ar_pre_payment_required_id",
            "ar_pre_payment_required_id"
        )

    @api.depends('em_platform_id', 'parent_id.implied_em_platform_id', 'company_id')
    def _compute_implied_em_platform_id(self):
        self._property_compute(
            "implied_em_platform_id",
            "em_platform_id",
            "em_platform_id"
        )

    @api.depends('transactional_billing_method_id', 'parent_id.implied_transactional_billing_method_id', 'company_id')
    def _compute_implied_transactional_billing_method_id(self):
        self._property_compute(
            "implied_transactional_billing_method_id",
            "transactional_billing_method_id",
            "transactional_billing_method_id"
        )

    @api.depends('renewal_billing_method_id', 'parent_id.implied_renewal_billing_method_id', 'company_id')
    def _compute_implied_renewal_billing_method_id(self):
        self._property_compute(
            "implied_renewal_billing_method_id",
            "renewal_billing_method_id",
            "renewal_billing_method_id"
        )

    @api.depends('ar_filing_billing_method_id', 'parent_id.implied_ar_filing_billing_method_id', 'company_id')
    def _compute_implied_ar_filing_billing_method_id(self):
        self._property_compute(
            "implied_ar_filing_billing_method_id",
            "ar_filing_billing_method_id",
            "ar_filing_billing_method_id"
        )

    @api.depends('sop_billing_method_id', 'parent_id.implied_sop_billing_method_id', 'company_id')
    def _compute_implied_sop_billing_method_id(self):
        self._property_compute(
            "implied_sop_billing_method_id",
            "sop_billing_method_id",
            "sop_billing_method_id"
        )

    @api.depends('renewal_proforma_required_id', 'parent_id.implied_renewal_proforma_required_id', 'company_id')
    def _compute_implied_renewal_proforma_required_id(self):
        self._property_compute(
            "implied_renewal_proforma_required_id",
            "renewal_proforma_required_id",
            "renewal_proforma_required_id"
        )

    @api.depends('billing_responsible_party_id', 'parent_id.implied_billing_responsible_party_id')
    def _compute_implied_billing_responsible_party_id(self):
        self._property_compute(
            "implied_billing_responsible_party_id",
            "billing_responsible_party_id"
        )

    @api.depends('billing_in_arrears_frequency_id', 'parent_id.implied_billing_in_arrears_frequency_id', 'company_id')
    def _compute_implied_billing_in_arrears_frequency_id(self):
        self._property_compute(
            "implied_billing_in_arrears_frequency_id",
            "billing_in_arrears_frequency_id",
            "billing_in_arrears_frequency_id"
        )

    @api.onchange("parent_id")
    def _compute_root_parent(self):
        for record in self:
            record.root_parent_id = record.get_root_parent()
            record.root_parent_name = record.root_parent_id.name

    def get_root_parent(self):
        """Get root parent (main account)."""
        parent = self
        while parent.parent_id:
            parent = parent.parent_id
        return parent

    def _get_address_display(self):
        args = {
            'street': self.street or '',
            'street2': self.street2 or '',
            'city': self.city or '',
            'state_code': self.state_id.code or '',
            'zip': self.zip or '',
            'country_code': self.country_id.code or '',
        }
        return "%(street)s %(street2)s %(city)s %(state_code)s %(zip)s %(country_code)s" % args

    def _get_name(self):
        if self.cgs_type == 'address':
            return self._get_address_display()
        else:
            return super()._get_name()

    def set_category_id(self, category_id):
        """Assign a tag to multiple contacts in one single query bypassing all the
        ORM triggers.

        This method should be used just for migration or bulk actions and the developer
        will be responsible for:
            1. Update all the computed fields depending on his changes.
            2. Check no constraint is violated.
        """
        self.env.cr.execute("""
        INSERT INTO res_partner_res_partner_category_rel (partner_id, category_id)
        SELECT UNNEST(%s), %s 
        ON CONFLICT (partner_id, category_id) DO NOTHING;""", (self.ids, category_id))

    def _get_address_details(self):
        return {
            'street': self.street or '',
            'street2': self.street2 or '',
            'city': self.city or '',
            'state_code': self.state_id.code or '',
            'zip': self.zip or '',
            'country_code': self.country_id.code or '',
        }

    @api.depends('signup_token')
    def _compute_signup_url(self):
        """ We redefine this function so that the field is recalculated if the value of the partner token changes.

        """
        super(Partner, self)._compute_signup_url()

    @api.onchange("parent_id", "billing_responsible_party_id")
    def check_responsible_party(self):
        top_level = self.env.ref('cgs.billing_responsible_party_top_level')

        for record in self:
            if record.cgs_type == 'account' and not record.parent_id and record.billing_responsible_party_id == self.env.ref('cgs.generic_inherit'):
                record.billing_responsible_party_id = top_level

    def tag_contact_as_gems_ra_admin(self):
        gemsra_tag = self.env.ref("cgs.gemsra-admin")
        for record in self:
            parent = record.get_root_parent()
            # Add the GEMS RA Admin tag to the Primary contact only if the account is a GEMS RA account
            # and none of the existing contacts under that account are already tagged as GEMS RA Admin.
            if (
                    record.cgs_type == 'contact'
                    and parent.implied_em_platform_id.value == 'gems-ra'
                    and not any(gemsra_tag in contact.category_id for contact in record.parent_id.contact_ids)
                    and any(cat.name.lower() == 'primary' for cat in record.category_id)
                    and gemsra_tag not in record.category_id
            ):
                record.with_context(adding_gemsra_category=True).write({
                    'category_id': [fields.Command.link(gemsra_tag.id)]
                })

    def write(self, vals):
        # Capture only partners where vendor_po is being set for the first time before initial write
        partners_to_propagate_vendor_po = self.filtered(
            lambda p: 'vendor_po' in vals and not p.vendor_po and vals.get('vendor_po')
        )
        res = super().write(vals)

        if not self.env.context.get('skip_update'):
            self.with_context(skip_update=True).onchange_implied_billing_responsible_party_id()

        partners_to_propagate_vendor_po._update_vendor_po(vals)
        self._update_invoices(vals)
        return res

    @api.onchange('parent_id')
    def _onchange_parent_id(self):
        for partner in self:
            if partner.parent_id:
                partner.vendor_po = partner.parent_id.vendor_po

    def _update_invoices(self, vals):
        vendor_po = vals.get('vendor_po', False)
        if vendor_po:
            # update vendor po on not paid and not cancelled invoices where the invoice belongs to
            # a child of the current account.
            if 'vendor_po' in vals:
                partners_with_vendor_po = self.filtered(lambda p: p.vendor_po)
                for partner in partners_with_vendor_po:
                    invoices = self.env['account.move'].search([
                        ('move_type', '=', 'out_invoice'),
                        ('partner_id.parent_id', '=', partner.id),
                        ('state', '!=', 'cancel'),
                        ('payment_state', '=', 'not_paid'),
                    ])
                    if invoices:
                        invoices.write({'vendor_po': partner.vendor_po})

    def _update_vendor_po(self, vals):
        # One-time child propagation
        for partner in self:
            children = partner.child_ids.filtered(lambda c: not c.vendor_po)
            if children:
                children.write({'vendor_po': partner.vendor_po})


    def _check_parent_vendor_po(self, vals_list):
        # Collect parent_ids that need lookup
        parent_ids = {
            vals.get('parent_id')
            for vals in vals_list
            if vals.get('parent_id') and not vals.get('vendor_po')
        }
        parents = self.env['res.partner'].browse(parent_ids).exists()
        parent_vendor_po_map = {
            parent.id: parent.vendor_po
            for parent in parents
        }
        # Add vendor_po from parent into vals if applicable
        for vals in vals_list:
            parent_id = vals.get('parent_id')
            if parent_id and not vals.get('vendor_po'):
                vals['vendor_po'] = parent_vendor_po_map.get(parent_id)

    @api.model_create_multi
    def create(self, vals_list):
        res = super().create(vals_list)
        res.tag_contact_as_gems_ra_admin()
        res.check_responsible_party()
        res.onchange_implied_billing_responsible_party_id()
        res._check_parent_vendor_po(vals_list)
        return res

    def _compute_show_sub_account_fields(self):
        top_level = self.env.ref('cgs.billing_responsible_party_top_level')
        for record in self:
            is_billing_top_parent = record.implied_billing_responsible_party_id.id == top_level.id
            record.show_sub_account_fields = is_billing_top_parent and self.parent_id

    @api.onchange('implied_billing_responsible_party_id')
    def onchange_implied_billing_responsible_party_id(self):
        self._compute_show_sub_account_fields()
        for record in self:
            record._adjust_fields(record.show_sub_account_fields)

    def _adjust_fields(self, is_billing_top_parent):
        if self.root_parent_id.id == self.id or not is_billing_top_parent:
            return True
        top_level = self.env.ref('cgs.billing_responsible_party_top_level')
        generic = self.env.ref('cgs.generic_inherit')
        response_deadline_obj = self.env.ref('cgs.response_deadline_inherit')
        generic_ids = (generic.id, top_level.id)
        field_defaults = {
            'property_billing_method_id': generic,
            'transactional_billing_method_id': generic,
            'renewal_billing_method_id': generic,
            'renewal_proforma_required_id': generic,
            'sub_renewal_timing_id': generic,
            'ar_filing_timing_id': generic,
            'ar_pre_payment_required_id': generic,
            'property_ar_subscription_product': response_deadline_obj,
            'property_ar_response_deadline_id': response_deadline_obj,
        }

        for record in self:
            for field_name, default_value in field_defaults.items():
                if record[field_name].id not in generic_ids:
                    setattr(record, field_name, default_value)

            if record.sub_renewal_default != SUBSCRIPTION_INHERIT_PARENT_SETTING[0]:
                record.sub_renewal_default = SUBSCRIPTION_INHERIT_PARENT_SETTING[0]

            if record.yearly_renewal_month != SUBSCRIPTION_INHERIT_PARENT_SETTING[0]:
                record.yearly_renewal_month = SUBSCRIPTION_INHERIT_PARENT_SETTING[0]

    @api.model
    def _fields_view_get(self, view_id=None, view_type='form', toolbar=False, submenu=False):
        if (not view_id) and (view_type == 'form') and self._context.get('custom_email_recipients'):
            view_id = self.env.ref('cgs.view_cgs_type_email_simple_form').id
        return super(Partner, self)._fields_view_get(view_id=view_id, view_type=view_type, toolbar=toolbar,
                                                    submenu=submenu)
