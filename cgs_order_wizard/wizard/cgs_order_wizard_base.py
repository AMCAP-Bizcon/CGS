from datetime import datetime, date

from odoo import models, fields
from odoo.addons.cgs.const import PRODUCT_NAME_RA_INCLUDED, PRODUCT_NAME_RA, PRODUCT_NAME_CERTIFIED_COPY_INCLUDED, \
    PRODUCT_NAME_CERTIFIED_COPY, PRODUCT_NAME_AR, PRODUCT_NAME_AR_OPT_IN


class CgsOrderWizardBase(models.AbstractModel):
    _name = 'cgs.order.wizard.base'
    _description = 'Base Wizard Model'

    wizard_id = fields.Many2one('cgs.order.wizard', required=True, ondelete='cascade')

    account_id = fields.Many2one('res.partner', related='wizard_id.ordered_for_id')

    state = fields.Selection(selection='_get_states', readonly=True, store=False)

    def _get_ra_product(self, jurisdiction_attribute_id):
        # This rule is likely WWI specific (WWI does not charge for RA service bundled with formations and
        # qualifications so this method can be overridden later if needed.
        product_name = self.env.get_record_name_by_xml_id(PRODUCT_NAME_RA)
        if jurisdiction_attribute_id.name == 'Delaware':
            if not self.env['sale.order']._is_renewal_open(self):
                product_name = PRODUCT_NAME_RA_INCLUDED
        return product_name

    def _get_ar_product(self, jurisdiction_attribute_id):
        product_name = None
        if jurisdiction_attribute_id.name == 'Delaware':
            if not self.env['sale.order']._is_renewal_open(self):
                product_name = self.env.get_record_name_by_xml_id(PRODUCT_NAME_AR_OPT_IN)
        return product_name or self._get_ar_product_based_on_ar_sub_product_setting().name

    def _get_cc_product(self, jurisdiction_attribute_id):
        # This rule is likely WWI specific (WWI has distinct pricing why certified copies are included with filings).
        if jurisdiction_attribute_id.name == 'Delaware':
            return PRODUCT_NAME_CERTIFIED_COPY_INCLUDED
        else:
            return PRODUCT_NAME_CERTIFIED_COPY

    def _get_default_expedite_level(self, jurisdiction):
        # this method may need to be updated to handle jurisdictions other than DE, but for now DE 24 hour is only
        # known use case
        return '24 Hour'

    def _get_states(self):
        return self._context.get('wizard_states')

    def action_create_quote(self):
        # Use the account company_id instead of the active company_id.
        # This is related to ticket (RTH-430)
        return self.with_company(self.account_id.company_id).wizard_id.create_quote()

    def _get_ar_product_based_on_ar_sub_product_setting(self, default=PRODUCT_NAME_AR_OPT_IN):
        order_wizard = self.env['cgs.order.wizard'].browse(self._context.get('active_id'))
        account = order_wizard.ordered_by_account_id
        product_unique_id = account.implied_ar_subscription_product.value or default
        # Check the account setting corresponds with an existing product.
        ar_product = self.env.ref(product_unique_id, raise_if_not_found=False)
        if not ar_product:
            ar_product = self.env.ref(default)
        return ar_product
