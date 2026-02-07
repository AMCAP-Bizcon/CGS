from odoo import api, SUPERUSER_ID
from odoo.addons.cgs.const import (PRODUCT_NAME_AR, PRODUCT_NAME_AR_OPT_IN, PRODUCT_NAME_AR_FILING_ONE_TIME,
                                   PRODUCT_NAME_AR_FROM_SUBS, PRODUCT_ID_FORMATION, PRODUCT_NAME_COA, PRODUCT_NAME_MANAGED_AR_RENEWAL,
                                   PRODUCT_NAME_AR_MANAGED_ONE_TIME)

def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    gems_ar_ids = [
        env.ref(PRODUCT_NAME_AR),
        env.ref(PRODUCT_NAME_AR_FILING_ONE_TIME),
        env.ref(PRODUCT_NAME_AR_FROM_SUBS),
        env.ref(PRODUCT_NAME_AR_OPT_IN),
        env.ref(PRODUCT_NAME_MANAGED_AR_RENEWAL),
        env.ref(PRODUCT_NAME_AR_MANAGED_ONE_TIME)
    ]
    tag = env.ref('cgs.gems_ar_sync', raise_if_not_found=False)
    for product in gems_ar_ids:
        product.tag_ids += tag


    gems_shipping_ids = [
        env.ref('cgs.product_template_overnight_shipping')
    ]
    shipping_tag = env.ref('cgs.gems_shipping', raise_if_not_found=False)
    for product in gems_shipping_ids:
        product.tag_ids += shipping_tag