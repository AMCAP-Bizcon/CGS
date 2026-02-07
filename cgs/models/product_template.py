from odoo import fields, models, api
from odoo.addons.cgs.const import PRODUCT_NAME_AR, PRODUCT_NAME_EIN_DOMESTIC, PRODUCT_NAME_S_CORP, PRODUCT_NAME_COA, \
    PRODUCT_NAME_IR, PRODUCT_NAME_AR_FILING_ONE_TIME, PRODUCT_NAME_WCL, PRODUCT_NAME_AR_OPT_IN, \
    PRODUCT_NAME_AR_FROM_SUBS, UCC_PRODUCTS_EXCLUDED_FROM_SERVICE, PRODUCT_NAME_DISSOLUTION_OR_CANCELLATION, \
    PRODUCT_NAME_WITHDRAWAL, PRODUCT_NAME_GOOD_STANDING, PRODUCT_NAME_KIT_DOMESTIC, PRODUCT_NAME_KIT_DOMESTIC_EXPRESS, PRODUCT_NAME_KIT_INTERNATIONAL, \
    PRODUCT_NAME_SEAL, PRODUCT_NAME_KIT_ELECTRONIC, PRODUCT_NAME_MANAGED_AR_RENEWAL, PRODUCT_NAME_AR_MANAGED_ONE_TIME


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    subscription_type = fields.Selection(default='none', required=True,
                                         selection=[('none', 'None'), ('periodic', 'Periodic'),
                                                    ('variable', 'Variable')])

    fulfillment_model = fields.Selection(default='cgs.fulfillment.unit', required=True,
                                         selection=[('cgs.fulfillment.unit', 'Default'),
                                                    ('cgs.fulfillment.dba', 'DBA'),
                                                    ('cgs.fulfillment.boat', 'Boat'),
                                                    ('cgs.fulfillment.ucc', 'UCC'),
                                                    ('cgs.fulfillment.audit', 'Audit'),
                                                    ('none', 'None')])

    multi_service_enabled = fields.Boolean(default=False,
                                           help="Select this fields to show this product in the order form's multi "
                                                "service tool")

    tag_ids = fields.Many2many('cgs.product.template.tag', string='Tags')

    create_unit = fields.Boolean(compute="_compute_create_unit", store=True)

    # The goal of this field is to allow order validation to prevent duplicate services from being included in an order
    # if not allowed for a given product distributions
    multi_allowed = fields.Boolean(default=False)
    is_ar_filing = fields.Boolean(
        string="Is Annual Report Filings",
        compute="_compute_is_ar_filing",
        store=True
    )
    
    @api.depends("tag_ids")
    def _compute_create_unit(self):
        # TODO: should we have additional conditions here?
        tag = self.env.ref("cgs.no_unit", raise_if_not_found=False)
        if not tag:
            self.create_unit = True
        else:
            for record in self:
                record.create_unit = tag not in record.tag_ids

    @api.depends('categ_id')
    def _compute_is_ar_filing(self):
        ar_categ = self.env.ref('cgs.product_category_annual_report_filings')
        for record in self:
            record.is_ar_filing = record.categ_id == ar_categ

    is_agent_service = fields.Boolean(
        string="Is Agent Service",
        compute="_compute_is_agent_service",
        store=True
    )
    @api.depends('tag_ids')
    def _compute_is_agent_service(self):
        for record in self:
            record.is_agent_service = record.is_agent_service_product()

    def _get_template_attribute_value(self, attribute_value):
        return self.env["product.template.attribute.value"].search(
            [('product_attribute_value_id', '=', attribute_value.id), ('product_tmpl_id', '=', self.id)])

    def is_formation(self):
        return self.name and 'formation' in self.name.casefold() and self.fulfillment_model != 'cgs.fulfillment.ucc'

    def is_qualification(self):
        return self.name and 'qualification' in self.name.casefold() and self.fulfillment_model != 'cgs.fulfillment.ucc'

    def _is_ar(self):
        return self.name and 'annual report' in self.name.casefold() and self.fulfillment_model != 'cgs.fulfillment.ucc'

    def _is_ar_subscription_with_filing(self):
        return (self == self.env.ref(PRODUCT_NAME_AR) or self == self.env.ref(PRODUCT_NAME_MANAGED_AR_RENEWAL)) and self.fulfillment_model != 'cgs.fulfillment.ucc'

    def _get_ar_automation_filing_product_ids(self):
        return [
            self.env.ref(PRODUCT_NAME_AR_MANAGED_ONE_TIME).id,
            self.env.ref(PRODUCT_NAME_AR_FROM_SUBS).id,
            self.env.ref(PRODUCT_NAME_AR_FILING_ONE_TIME).id,
        ]

    def _is_ar_automation_filing_products(self):
        return self.id in self._get_ar_automation_filing_product_ids()

    def _is_ar_opt_in(self):
        return self == self.env.ref(PRODUCT_NAME_AR_OPT_IN) and self.fulfillment_model != 'cgs.fulfillment.ucc'

    def _is_ra(self):
        is_coa = self._is_coa()
        if is_coa:
            return False
        return self.name and 'registered agent' in self.name.casefold() and self.fulfillment_model != 'cgs.fulfillment.ucc'

    def _is_subscription(self):
        return not self.subscription_type == 'none'

    def _is_boat(self):
        return self.name and 'boat' in self.name.casefold()

    def _is_dba(self):
        return self.name and 'dba' in self.name.casefold()

    def _is_ein(self):
        return self.name and self.name == PRODUCT_NAME_EIN_DOMESTIC

    def is_file_ucc_1(self):
        return self.name and 'file ucc-1' in self.name.casefold() and self.fulfillment_model == 'cgs.fulfillment.ucc'

    def is_file_ucc_3(self):
        return self.name and 'file ucc-3' in self.name.casefold() and self.fulfillment_model == 'cgs.fulfillment.ucc'

    def _is_scorp(self):
        return self.name and self.name == PRODUCT_NAME_S_CORP

    def _is_coa(self):
        return self.name and self.name == PRODUCT_NAME_COA

    def _is_wcl(self):
        return self.name and self.name == PRODUCT_NAME_WCL

    def _is_ir(self):
        return self.name and self.name == PRODUCT_NAME_IR

    def _is_ar_one_time(self):
        return self == self.env.ref(PRODUCT_NAME_AR_FILING_ONE_TIME)

    def _is_ar_from_subs(self):
        return self == self.env.ref(PRODUCT_NAME_AR_FROM_SUBS)

    def _is_dissolution(self):
        return self.name and self.name == PRODUCT_NAME_DISSOLUTION_OR_CANCELLATION

    def _is_withdrawal(self):
        return self.name and self.name == PRODUCT_NAME_WITHDRAWAL

    def _is_cogs(self):
        return self.name and self.name == PRODUCT_NAME_GOOD_STANDING

    def _is_kit_domestic(self):
        return self.name and self.name == PRODUCT_NAME_KIT_DOMESTIC

    def _is_kit_domestic_express(self):
        return self.name and self.name == PRODUCT_NAME_KIT_DOMESTIC_EXPRESS

    def _is_kit_electronic(self):
        return self.name and self.name == PRODUCT_NAME_KIT_ELECTRONIC

    def _is_kit_international(self):
        return self.name and self.name == PRODUCT_NAME_KIT_INTERNATIONAL

    def _is_kit(self):
        return self.name and 'kit' in self.name.casefold()

    def _is_seal(self):
        return self.name and self.name == PRODUCT_NAME_SEAL

    def _attribute_line_enabled(self, attr_name):
        for line in self.attribute_line_ids:
            if line.display_name == attr_name:
                return True
        return False

    def _get_enabled_attr_val_ids(self):
        attr_lines = self.env['product.template.attribute.line'].search(
            [
                ('product_tmpl_id', '=', self.id)
            ]
        ).read(['attribute_id'])

        return [attr_line['attribute_id'][0] for attr_line in attr_lines]

    def get_valid_attribute_values(self, selected_attribute_ids, attribute_id=None, attribute_name=None):
        domain = [('product_tmpl_id', '=', self.id)]
        for selected_attribute in selected_attribute_ids:
            sub_domain = [
                '&',
                ('product_template_attribute_value_ids.id', '=', selected_attribute["value_id"]),
                ('product_template_attribute_value_ids.attribute_id.name', '=', selected_attribute["attribute_name"])
            ]
            domain.extend(sub_domain)

        products = self.env['product.product'].search(domain)
        attribute_ids = products.mapped('product_template_attribute_value_ids').filtered(
            lambda attr: (attr.attribute_id.id == attribute_id if attribute_id else False) or
                         (attr.attribute_id.name == attribute_name if attribute_name else False)
        ).mapped('id')
        return attribute_ids

    def get_ucc_products(self, with_addons=False):
        domain = [('fulfillment_model', '=', 'cgs.fulfillment.ucc')]

        # If with_addons is False, exclude the addons
        if not with_addons:
            domain += [('name', 'not in', UCC_PRODUCTS_EXCLUDED_FROM_SERVICE)]

        ucc_product_templates = self.search(domain)
        return ucc_product_templates

    def get_dba_products(self):
        dba_product_templates = self.search([('fulfillment_model', '=', 'cgs.fulfillment.dba')])
        return dba_product_templates

    def is_kit(self):
        return self._is_kit_electronic() or self._is_kit_domestic() or self._is_kit_domestic_express() or self._is_kit_international()

    def _is_ar_subscription(self):
        return self._is_ar() and self._is_subscription()

    def _get_agent_service_tags(self):
        return self.env.ref('cgs.special_representation') + self.env.ref('cgs.contract_agents')

    def is_agent_service_product(self):
        return self in self.get_agent_services_products(True)

    # Return the agent services initial products and renewal products(if needed)
    def get_agent_services_products(self, need_renewal_products=False):
        tag_ids = self._get_agent_service_tags().ids
        agent_services_templates = self.search([('tag_ids', 'in', tag_ids)])
        if need_renewal_products:
            for product in agent_services_templates:
                if hasattr(product, "get_renewal_product"):
                    agent_services_templates |= product.get_renewal_product()
        return agent_services_templates


    def _is_next_filing_ar_filing_product(self):
        return (self._is_ar_one_time() or self._is_ar_from_subs() or self._is_ar_subscription_with_filing() or
                self == self.env.ref(PRODUCT_NAME_AR_MANAGED_ONE_TIME))