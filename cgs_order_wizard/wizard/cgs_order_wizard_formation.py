from odoo import fields, models, api
from odoo.addons.cgs.const import HAAG_COUNTRIES, PRODUCT_NAME_FORMATION, \
    PRODUCT_NAME_CERTIFIED_COPY, PRODUCT_NAME_GOOD_STANDING, PRODUCT_NAME_S_CORP, PRODUCT_NAME_SEAL, \
    PRODUCT_NAME_EIN_DOMESTIC, PRODUCT_NAME_EIN_INTERNATIONAL, PRODUCT_NAME_KIT_ELECTRONIC, \
    PRODUCT_NAME_KIT_DOMESTIC_EXPRESS, PRODUCT_NAME_KIT_DOMESTIC, PRODUCT_NAME_KIT_INTERNATIONAL, \
    PRODUCT_NAME_APOSTILLE, PRODUCT_NAME_AR, PRODUCT_NAME_RA


class CgsOrderWizardFormation(models.TransientModel):
    _name = 'cgs.order.wizard.formation'
    _inherit = 'cgs.order.wizard.base'
    _description = 'Formation'

    jurisdiction_ptav_id = fields.Many2one(comodel_name='product.template.attribute.value', required=True,
                                                string='Jurisdiction',
                                                domain=[('attribute_id.name', '=', 'Jurisdiction'),
                                                        ('product_tmpl_id.name', '=', PRODUCT_NAME_FORMATION)])

    filing_speed_ptav_id = fields.Many2one(comodel_name='product.template.attribute.value', required=True,
                                           string='Filing Speed')

    available_filing_speed_ids = fields.One2many(comodel_name='product.template.attribute.value',
                                                 compute='_compute_filing_speeds')

    registered_agent_service = fields.Boolean(default=True)
    annual_report_service = fields.Boolean()
    good_standing_certificate = fields.Boolean()
    certified_copy = fields.Boolean()
    seal = fields.Boolean()
    apostille = fields.Boolean()

    @api.model
    def fields_get(self, allfields=None, attributes=None):
        res = super(CgsOrderWizardFormation, self).fields_get(allfields, attributes)
        if 'registered_agent_service' in res:
            res['registered_agent_service']['string'] = self.env.get_record_name_by_xml_id(PRODUCT_NAME_RA)
        if 'annual_report_service' in res:
            res['annual_report_service']['string'] = self._get_ar_product_based_on_ar_sub_product_setting().name
        return res

    # S Corp is implemented however, it will be hidden for initial release.  WWI doe not offer this service, but it
    # will be needed for CC and other lobs
    s_corp = fields.Boolean()

    kit_style = fields.Selection(selection=[('electronic', 'Electronic'), ('domestic', 'Domestic'),
                                            ('domestic_express_shipping', 'Domestic Express Shipping'),
                                            ('international', 'International')])

    ein = fields.Selection(string='EIN', selection=[('domestic', 'Domestic'), ('international', 'International')])

    state = fields.Selection(default='formation')

    @api.depends('jurisdiction_ptav_id')
    def _compute_filing_speeds(self):
        for formation in self:
            # Query for filing speeds available for fomations in the selected jurisdiction and entity type from previous screen
            filing_speeds = self.env['product.template.attribute.value'].search(
                [('product_tmpl_id.name', '=', PRODUCT_NAME_FORMATION),

                 ('ptav_product_variant_ids.product_template_attribute_value_ids.name', '=',
                  formation.jurisdiction_ptav_id.name),

                 ('ptav_product_variant_ids.product_template_attribute_value_ids.name', '=',
                  formation._get_entity_type()),

                 ('attribute_id.name', '=', 'Filing Speed')])
            formation.available_filing_speed_ids = filing_speeds

    def _get_entity_type(self):
        # This may need to be rethought in the future, ideally the wizard sub steps would not need an
        # entity type, but to accurately calculate product template attributes, entity type must be used
        return self.wizard_id.entity_wizard_id.entity_selection_ids[0].entity_id.entity_type

    def _create_order_lines(self, order_id, entity_id):
        order_id._create_order_line(PRODUCT_NAME_FORMATION, entity_id, self.jurisdiction_ptav_id,
                                    self.filing_speed_ptav_id)

        if self.registered_agent_service:
            ra_product_name = self._get_ra_product(self.jurisdiction_ptav_id)
            order_id._create_order_line(ra_product_name, entity_id, self.jurisdiction_ptav_id)

        if self.annual_report_service:
            ar_product_name = self._get_ar_product(self.jurisdiction_ptav_id)
            order_id._create_order_line(ar_product_name, entity_id, self.jurisdiction_ptav_id)

        if self.good_standing_certificate:
            order_id._create_order_line(PRODUCT_NAME_GOOD_STANDING, entity_id, self.jurisdiction_ptav_id)

        if self.certified_copy:
            cc_product_name = self._get_cc_product(self.jurisdiction_ptav_id)
            product = order_id._get_product(cc_product_name, entity_id, self.jurisdiction_ptav_id,
                                            self.filing_speed_ptav_id)
            if not product:
                # Expedited certified copies are not available in all jurisdictions, so defaulting to routine if
                # variant for selected filing speed does not exist
                product = order_id._get_product(cc_product_name, entity_id, self.jurisdiction_ptav_id,
                                                filing_speed_name='Routine')

            order_id._create_order_line(cc_product_name, product=product)

        if self.seal:
            order_id._create_order_line(PRODUCT_NAME_SEAL, entity_id, self.jurisdiction_ptav_id)

        if self.s_corp:
            order_id._create_order_line(PRODUCT_NAME_S_CORP)

        if self.kit_style:
            if self.kit_style == 'electronic':
                order_id._create_order_line(PRODUCT_NAME_KIT_ELECTRONIC)
            if self.kit_style == 'domestic':
                order_id._create_order_line(PRODUCT_NAME_KIT_DOMESTIC)
            elif self.kit_style == 'domestic_express_shipping':
                order_id._create_order_line(PRODUCT_NAME_KIT_DOMESTIC_EXPRESS)
            elif self.kit_style == 'international':
                order_id._create_order_line(PRODUCT_NAME_KIT_INTERNATIONAL)

        if self.ein == 'domestic':
            order_id._create_order_line(PRODUCT_NAME_EIN_DOMESTIC, entity_id)

        if self.ein == 'international':
            order_id._create_order_line(PRODUCT_NAME_EIN_INTERNATIONAL, entity_id)

        if self.apostille:
            order_id._create_order_line(PRODUCT_NAME_APOSTILLE, entity_id, self.jurisdiction_ptav_id)

    def action_next(self):
        return self.wizard_id._navigate_qualifications()

    def action_previous(self):
        return self.wizard_id._navigate_configuration()
