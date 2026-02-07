import logging
from odoo import api, SUPERUSER_ID

_logger = logging.getLogger(__name__)

def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    exclude_tag = env.ref('cgs.exclude_products')
    target_product_xml_ids = [
        "cgs.product_template_registered_agent_service_renewal",
        "cgs.product_template_managed_annual_report_renewal_fee_only",
        "cgs.product_template_managed_annual_report_service_state_fee",
        "cgs.product_template_managed_annual_report_renewal_service_state_fee",
        "cgs.product_template_managed_annual_report_filing_state_fee_only"
    ]

    for product_id in target_product_xml_ids:
        env.ref(product_id).tag_ids += exclude_tag
        _logger.info(f"Products : '{env.ref(product_id).tag_ids}")
