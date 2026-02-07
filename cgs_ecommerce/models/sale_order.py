from odoo import models, fields


class SaleOrder(models.Model):
    _inherit = 'sale.order'
    _sql_constraints = [
        ('external_order_id_unique', 'UNIQUE(external_order_id)', 'The external order id must be unique!'),
    ]

    waiting_for_ecommerce = fields.Boolean()

    external_order_id = fields.Char(string='External Order Id', index=True, size=36)
