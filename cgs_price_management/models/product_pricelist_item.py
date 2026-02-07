from odoo import models, fields

class CustomPricelistItem(models.Model):
    _inherit = 'product.pricelist.item'

    service_name = fields.Char(related='product_id.name', store=True)
    cost = fields.Float(related='product_id.standard_price', store=True)
    jurisdiction_name = fields.Char(related='product_id.jurisdiction_name', store=True)
    entity_type_name = fields.Char(related='product_id.entity_type_name', store=True)
    filing_speed_name = fields.Char(related='product_id.filing_speed_name', store=True)
