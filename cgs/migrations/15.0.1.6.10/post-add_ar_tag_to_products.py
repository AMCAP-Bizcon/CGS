from odoo import api, SUPERUSER_ID

def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    products = env['product.template'].search([('name', 'ilike', 'annual report')])
    tag = env.ref('cgs.ar_product', raise_if_not_found=False)
    for product in products:
        product.tag_ids += tag
