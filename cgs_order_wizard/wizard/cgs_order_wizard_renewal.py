import datetime
from datetime import date, timedelta
from odoo import fields, models, api
from odoo.exceptions import ValidationError
from odoo.addons.cgs.const import PRODUCT_NAME_QUALIFICATION, PRODUCT_NAME_AR, PRODUCT_NAME_RA, \
    PRODUCT_NAME_RA_RENEWAL, PRODUCT_NAME_AR_RENEWAL


class CgsOrderWizardRenewal(models.TransientModel):
    _name = 'cgs.order.wizard.renewal'
    _inherit = 'cgs.order.wizard.base'
    _description = 'Renewals'

    jurisdiction_attribute_ids = fields.Many2many(comodel_name='product.template.attribute.value',
                                                  relation='cgs_order_wizard_renewal_jurisdiction_rel',
                                                  domain=[('attribute_id.name', '=', 'Jurisdiction'),
                                                          ('product_tmpl_id.name', '=', PRODUCT_NAME_QUALIFICATION)])

    registered_agent_service = fields.Boolean(default=True)
    annual_report_service = fields.Boolean()

    # This is the date a quote will automatically convert to an order
    auto_convert_date = fields.Date(required=True,
                                    default=lambda self: fields.Date.to_date(fields.Date.today() + timedelta(days=60)),
                                    help='The quote will automatically be converted to an order on this date '
                                         'and it is not converted sooner.')

    state = fields.Selection(default='renewals')

    def _create_order_lines(self, order_id, entity_id):
        for jurisdiction in self.jurisdiction_attribute_ids:

            if self.registered_agent_service:
                order_id._create_order_line(self.get_ra_renewal_product_name(), entity_id, jurisdiction)

            if self.annual_report_service:
                order_id._create_order_line(self.get_ar_renewal_product_name(), entity_id, jurisdiction)

    @api.constrains('jurisdiction_attribute_ids')
    def _constrains_jurisdictions(self):
        if len(self.jurisdiction_attribute_ids) < 1:
            raise ValidationError('Please select at least one jurisdiction.')

    def action_previous(self):
        return self.wizard_id._navigate_configuration()

    @api.model
    def fields_get(self, *args, **kwargs):
        res = super().fields_get(*args, **kwargs)
        if 'registered_agent_service' in res:
            res['registered_agent_service']['string'] = self.get_ra_renewal_product_name()
        if 'annual_report_service' in res:
            res['annual_report_service']['string'] = self.get_ar_renewal_product_name()
        return res

    def get_ra_renewal_product_name(self):
        return self.env.get_record_name_by_xml_id(PRODUCT_NAME_RA_RENEWAL)

    def get_ar_renewal_product_name(self):
        return self._get_ar_product_based_on_ar_sub_product_setting(PRODUCT_NAME_AR_RENEWAL).name
