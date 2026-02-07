from odoo import models, fields


class CgsFulfillmentBase(models.AbstractModel):
    _inherit = 'cgs.fulfillment.base'

    waiting_for_ecommerce = fields.Boolean(related="order_id.waiting_for_ecommerce")
