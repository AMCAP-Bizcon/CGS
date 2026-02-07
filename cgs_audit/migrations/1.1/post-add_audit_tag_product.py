from odoo import api, SUPERUSER_ID
from odoo.addons.cgs.const import PRODUCT_NAME_RA, PRODUCT_NAME_AR, PRODUCT_NAME_CHANGE_OF_AGENT, PRODUCT_NAME_REINSTATEMENT
import logging


def migrate(cr, version):
    _logger = logging.getLogger(__name__)
    _logger.info("Running migration to add audit tags to product template")
    env = api.Environment(cr, SUPERUSER_ID, {})
    audit_services_ids = [
        env.ref(PRODUCT_NAME_AR),
        env.ref(PRODUCT_NAME_RA),
        env.ref(PRODUCT_NAME_CHANGE_OF_AGENT),
        env.ref(PRODUCT_NAME_REINSTATEMENT),
    ]
    tag = env.ref('cgs.audit', raise_if_not_found=False)
    for product in audit_services_ids:
        product.tag_ids += tag
