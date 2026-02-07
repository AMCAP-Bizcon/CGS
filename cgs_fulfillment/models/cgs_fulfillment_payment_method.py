from odoo import models, fields, api
from odoo.exceptions import ValidationError


class CgsFulfillmentPaymentMethod(models.Model):
    ''' Model for capturing payment method associated with disbursement during fulfillment
    '''

    _inherit = ['mail.activity.mixin', 'mail.thread']
    _name = 'cgs.fulfillment.payment.method'
    _description = 'Model for capturing state and other disbursements made during fulfillment'
    _check_company_auto = True

    company_id = fields.Many2one('res.company', 'Company', required=True, default=lambda self: self.env.company)

    name = fields.Char(store=True, tracking=True)

    active = fields.Boolean(default=True, tracking=True)
