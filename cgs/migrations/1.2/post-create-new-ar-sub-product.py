from odoo import api, SUPERUSER_ID
from odoo.addons.cgs.const import PRODUCT_NAME_AR, PRODUCT_NAME_AR_FILING_ONE_TIME


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    existing_ar_product = env['product.template'].search([('name', '=', PRODUCT_NAME_AR)])
    if existing_ar_product:
        new_product = existing_ar_product.copy({
            'name': 'Managed Annual Report Renewal (Service + State Fee)'
        })
        env['ir.model.data'].create({
            'name': 'product_template_managed_annual_report_renewal_service_state_fee',
            'module': 'cgs',
            'noupdate': True,
            'model': 'product.template',
            'res_id': new_product.id
        })

    existing_ar_one_time_product = env['product.template'].search([('name', '=', PRODUCT_NAME_AR_FILING_ONE_TIME)])
    if existing_ar_one_time_product:
        new_product_one_time = existing_ar_one_time_product.copy({
            'name': 'Managed Annual Report - One Time'
        })
        env['ir.model.data'].create({
            'name': 'product_template_managed_annual_report_one_time',
            'module': 'cgs',
            'noupdate': True,
            'model': 'product.template',
            'res_id': new_product_one_time.id
        })
