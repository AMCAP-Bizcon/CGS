import traceback

from odoo import api, SUPERUSER_ID
from odoo.addons.cgs.const import PRODUCT_NAME_RA, PRODUCT_NAME_AR, PRODUCT_NAME_CHANGE_OF_AGENT, PRODUCT_ID_FAA_SPECIAL_REPRESENTATION
import logging


def migrate(cr, version):
    _logger = logging.getLogger(__name__)
    _logger.info("Running migration to add agent services tags to respective templates")
    env = api.Environment(cr, SUPERUSER_ID, {})
    mapping = {
        PRODUCT_NAME_AR: 'cgs.enrollment',
        PRODUCT_NAME_RA: 'cgs.enrollment',
        PRODUCT_NAME_CHANGE_OF_AGENT: 'cgs.additional_services',
        PRODUCT_ID_FAA_SPECIAL_REPRESENTATION: 'cgs.special_representation',
    }

    for product_xml_id, tag_xml_id in mapping.items():
        product = env.ref(product_xml_id)
        tag = env.ref(tag_xml_id)
        # Add tag if not already tagged
        if tag not in product.tag_ids:
            product.tag_ids += tag
