from odoo import api, SUPERUSER_ID
from odoo.addons.cgs.const import PRODUCT_NAME_AR


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})

    product = env.ref(PRODUCT_NAME_AR)

    tag = env.ref('cgs.audit_quantity', raise_if_not_found=False)
    product.tag_ids += tag
