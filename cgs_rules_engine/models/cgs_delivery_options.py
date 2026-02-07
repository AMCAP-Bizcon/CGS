from odoo import models, fields, api
import logging

class DeliveryOptions(models.Model):
    _name = 'cgs.delivery.options'
    _description = 'Delivery Options'

    name = fields.Char(string='Name', required=True)
    active = fields.Boolean(string='Active', default=True)