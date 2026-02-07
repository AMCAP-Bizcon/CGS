from odoo import models
from odoo.addons.cgs.const import PRODUCT_NAME_RA


class CgsOrderWizardRenewal(models.TransientModel):
    _inherit = 'cgs.order.wizard.renewal'

    def get_ra_renewal_product_name(self):
        return self.env.ref(PRODUCT_NAME_RA).get_renewal_product().name

    def get_ar_renewal_product_name(self):
        return self._get_ar_product_based_on_ar_sub_product_setting().get_renewal_product().name
