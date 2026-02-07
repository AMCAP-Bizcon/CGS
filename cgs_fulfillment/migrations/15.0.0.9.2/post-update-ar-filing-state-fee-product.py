from odoo import api, SUPERUSER_ID

def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    ar_state_fee_product = env.ref('cgs.product_template_managed_annual_report_filing_state_fee_only')
    ar_state_fee_product.update({
        'default_fulfillment_status': 'action_required',
        'default_action_required_reason_id': env.ref("cgs_fulfillment.AR_reason_need_review").id,
    })