from odoo import models, fields, api
from odoo.exceptions import ValidationError


class CgsFulfillmentPayee(models.Model):
    ''' Model for capturing payment method associated with disbursement during fulfillment
    '''

    _inherit = ['mail.activity.mixin', 'mail.thread']
    _name = 'cgs.fulfillment.payee'
    _description = 'Model for capturing payee for state and other disbursements made during fulfillment'
    _order = 'name'

    name = fields.Char(store=True, tracking=True)
