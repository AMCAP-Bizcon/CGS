from odoo import api, SUPERUSER_ID
from odoo.addons.cgs.const import PRODUCT_NAME_AR_FILING_ONE_TIME,PRODUCT_NAME_REINSTATEMENT,PRODUCT_ID_FORMATION,PRODUCT_ID_DISSOLUTION_OR_CANCELLATION,PRODUCT_ID_QUALIFICATION,PRODUCT_ID_CONTRACT_AGENTS,PRODUCT_ID_SPECIAL_AGENT_DEPT_OF_INSURANCE,PRODUCT_ID_SPECIAL_AGENT_SERVICE_FMCSA


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    recommended_tag = env.ref('cgs.audit_recommendations')
    audit_tag = env.ref('cgs.audit')
    #Audit recommendation products
    audit_products = [
        env.ref(PRODUCT_NAME_AR_FILING_ONE_TIME),
        env.ref(PRODUCT_NAME_REINSTATEMENT),
        env.ref(PRODUCT_ID_DISSOLUTION_OR_CANCELLATION),
        env.ref(PRODUCT_ID_QUALIFICATION),
        env.ref(PRODUCT_ID_FORMATION)
    ]
    for audit_product in audit_products:
        tag_products(recommended_tag, audit_product)

    # Service products
    service_products = [
        env.ref(PRODUCT_ID_SPECIAL_AGENT_DEPT_OF_INSURANCE),
        env.ref(PRODUCT_ID_SPECIAL_AGENT_SERVICE_FMCSA),
        env.ref(PRODUCT_ID_CONTRACT_AGENTS),
    ]

    for service_product in service_products:
        tag_products(audit_tag, service_product)


def tag_products(tag, product):
    if tag not in product.tag_ids:
        product.tag_ids += tag

