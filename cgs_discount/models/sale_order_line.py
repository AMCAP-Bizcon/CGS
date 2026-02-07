from odoo import api, models, fields
from odoo.exceptions import ValidationError


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    discount_type = fields.Selection(default='fixed')