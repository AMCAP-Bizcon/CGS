from odoo import fields, models, api
from odoo.exceptions import ValidationError
from odoo.addons.cgs.const import PRODUCT_NAME_QUALIFICATION, PRODUCT_NAME_AR, PRODUCT_NAME_GOOD_STANDING, PRODUCT_NAME_RA
from odoo.addons.cgs_order_wizard.const import ORDER_TEMPLATE_FORMATION, ORDER_TEMPLATE_QUALIFICATIONS


class CgsOrderWizardQualification(models.TransientModel):
    _name = 'cgs.order.wizard.qualification'
    _inherit = 'cgs.order.wizard.base'
    _description = 'Qualifications'

    jurisdiction_attribute_ids = fields.Many2many(comodel_name='product.template.attribute.value',
                                                  relation='cgs_order_wizard_jurisdiction_rel',
                                                  domain=[('attribute_id.name', '=', 'Jurisdiction'),
                                                          ('product_tmpl_id.name', '=', PRODUCT_NAME_QUALIFICATION)])

    filing_speed_id = fields.Many2one(comodel_name='product.attribute.value',
                                      domain=[('attribute_id.name', '=', 'Filing Speed'),
                                              ('name', 'in', ['Routine', 'Expedited'])])

    registered_agent_service = fields.Boolean(default=True)
    annual_report_service = fields.Boolean()
    good_standing_certificate = fields.Boolean()
    certified_copy = fields.Boolean()

    state = fields.Selection(default='qualifications')

    @api.model
    def fields_get(self, allfields=None, attributes=None):
        res = super(CgsOrderWizardQualification, self).fields_get(allfields, attributes)
        if 'registered_agent_service' in res:
            res['registered_agent_service']['string'] = self.env.get_record_name_by_xml_id(PRODUCT_NAME_RA)
        if 'annual_report_service' in res:
            res['annual_report_service']['string'] = self._get_ar_product_based_on_ar_sub_product_setting().name
        return res

    def _create_order_lines(self, order_id, entity_id):
        for jurisdiction in self.jurisdiction_attribute_ids:

            qualification_product = order_id._get_product(PRODUCT_NAME_QUALIFICATION, entity_id, jurisdiction,
                                                          self.filing_speed_id)
            if not qualification_product:
                # In some jurisdictions (e.g. DE) Expedited filing speed is not available as they have multiple
                # levels of expedite
                default_expedite_level = self._get_default_expedite_level(jurisdiction)
                qualification_product = order_id._get_product(PRODUCT_NAME_QUALIFICATION, entity_id, jurisdiction,
                                                              filing_speed_name=default_expedite_level)

            order_id._create_order_line(PRODUCT_NAME_QUALIFICATION, product=qualification_product)

            if self.registered_agent_service:
                ra_product_name = self._get_ra_product(jurisdiction)
                order_id._create_order_line(ra_product_name, entity_id, jurisdiction)

            if self.annual_report_service:
                ar_product_name = self._get_ar_product(jurisdiction)
                order_id._create_order_line(ar_product_name, entity_id, jurisdiction)

            if self.good_standing_certificate:
                order_id._create_order_line(PRODUCT_NAME_GOOD_STANDING, entity_id, jurisdiction)

            if self.certified_copy:
                cc_product_name = self._get_cc_product(jurisdiction)

                product = order_id._get_product(cc_product_name, entity_id, jurisdiction,
                                                self.filing_speed_id)
                if not product:
                    # Expedited certified copies are not available in all jurisdictions, so defaulting to routine if
                    # variant for selected filing speed does not exist
                    product = order_id._get_product(cc_product_name, entity_id, jurisdiction,
                                                    filing_speed_name='Routine')
                order_id._create_order_line(cc_product_name, product=product)

    @api.constrains('jurisdiction_attribute_ids')
    def _constrains_entities(self):
        if self.wizard_id.order_template == ORDER_TEMPLATE_QUALIFICATIONS:
            if len(self.jurisdiction_attribute_ids) < 1:
                raise ValidationError('Please select at least one jurisdiction.')
        if self.wizard_id.formation_wizard_id:
            formation_jurisdictions = {self.wizard_id.formation_wizard_id.jurisdiction_ptav_id.name}
        else:
            formation_jurisdictions = set(
                self.wizard_id.entity_wizard_id.entity_selection_ids.entity_id.domestic_jurisdiction_id.mapped('name')
            )
        for jurisdiction in self.jurisdiction_attribute_ids:
            if jurisdiction.name in formation_jurisdictions:
                raise ValidationError('Please ensure the jurisdictions selected for qualification '
                                      'do not match the formation jurisdiction - %s.' % ', '.join(formation_jurisdictions)
                                      )

    def action_previous(self):
        if self.wizard_id.order_template == ORDER_TEMPLATE_FORMATION:
            return self.wizard_id._navigate_formation()
        else:
            return self.wizard_id._navigate_configuration()
