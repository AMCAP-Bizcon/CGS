from odoo import fields, models, api
from odoo.addons.cgs.const import (
    JURISDICTION_ATTR_NAME,
    SUB_JURISDICTION_ATTR_NAME,
    JURISDICTION_TYPE_ATTR_NAME,
)

class ProductSupplierinfo(models.Model):
    _inherit = 'product.supplierinfo'

    jurisdiction_id = fields.Many2one(related='product_id.jurisdiction_id', string=JURISDICTION_ATTR_NAME, store=True)
    sub_jurisdiction_id = fields.Many2one(related='product_id.sub_jurisdiction_id', string=SUB_JURISDICTION_ATTR_NAME,
                                          store=True)
    jurisdiction_type_id = fields.Many2one(related='product_id.jurisdiction_type_id',
                                           string=JURISDICTION_TYPE_ATTR_NAME, store=True)
    filing_speed_name = fields.Char(related='product_id.filing_speed_name', string="Filing Speed", store=True)
    entity_type_name = fields.Char(related='product_id.entity_type_name', string="Entity Type", store=True)

    # Overriding the company_id field to change the default value to false rather than from the env
    company_id = fields.Many2one(default=False)

    # Overriding the price field to remove the sum amount being shown when applying group by operation
    price = fields.Float(group_operator=False)
