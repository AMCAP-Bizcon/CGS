from odoo import api, SUPERUSER_ID


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    audit_product_template_id = env.ref("cgs.product_template_audit")
    audit_product_template_id.fulfillment_model = 'cgs.fulfillment.audit'
