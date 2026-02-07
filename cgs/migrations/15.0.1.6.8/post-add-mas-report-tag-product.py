from odoo import api, SUPERUSER_ID
from odoo.addons.cgs.const import PRODUCT_NAME_RA, PRODUCT_NAME_AR, PRODUCT_NAME_CHANGE_OF_AGENT, \
    PRODUCT_ID_DISSOLUTION_OR_CANCELLATION, PRODUCT_ID_FORMATION, PRODUCT_ID_QUALIFICATION, PRODUCT_ID_WITHDRAWAL
import logging


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})

    _logger = logging.getLogger(__name__)
    _logger.info("Running migration to add mas report tags to product template")
    env = api.Environment(cr, SUPERUSER_ID, {})
    audit_services_ids = [
        env.ref(PRODUCT_NAME_AR),
        env.ref(PRODUCT_NAME_RA),
        env.ref(PRODUCT_NAME_CHANGE_OF_AGENT),
        env.ref(PRODUCT_ID_DISSOLUTION_OR_CANCELLATION),
        env.ref(PRODUCT_ID_FORMATION),
        env.ref(PRODUCT_ID_QUALIFICATION),
        env.ref(PRODUCT_ID_WITHDRAWAL),
    ]
    tag = env.ref('cgs.mas_report_export', raise_if_not_found=False)
    for product in audit_services_ids:
        product.tag_ids += tag
