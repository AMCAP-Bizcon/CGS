from odoo import models, fields


class Webhook(models.Model):
    _name = 'cgs.fulfillment.webhook.option'
    _description = 'Order Webhook'

    name = fields.Char(string='Name', required=True, readonly=False)
    fulfillment_unit_id = fields.One2many('cgs.fulfillment.unit', 'webhook_option')
    status = fields.Char(string='Status')


