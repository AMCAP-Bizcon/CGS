from odoo import api, SUPERUSER_ID
import logging

def migrate(cr, version):
    _logger = logging.getLogger(__name__)
    _logger.info("Running migration to update vendor to be company independent or archive the vendor")
    env = api.Environment(cr, SUPERUSER_ID, {})
    # Set company_id of all vendors to empty
    vendors = env['res.partner'].search([('cgs_type', '=', 'vendor')])
    vendors.write({'company_id': False})

    # Archive those vendors that doesn't have any fulfillment
    vendor_with_fulfillment = env["cgs.fulfillment.workflow"].search(
        [
            ('vendor', '!=', False)
        ]
    ).mapped('vendor')
    (vendors - vendor_with_fulfillment).write({'active': False})
