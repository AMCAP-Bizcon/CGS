from collections import defaultdict

from odoo import api, models, fields
from odoo.addons.cgs.const import CRITERIA_ACCOUNT, CRITERIA_CONTACT


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    global_discount_type = fields.Selection(default='fixed')

    global_order_discount = fields.Float(string='Discount')