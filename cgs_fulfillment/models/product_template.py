from odoo import fields, models
from odoo.addons.cgs_fulfillment.models.cgs_fulfillment_workflow import STATUS_SELECTION


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    default_fulfillment_status = fields.Selection(selection=STATUS_SELECTION, default='ready', required=True)
    default_action_required_reason_id = fields.Many2one('cgs.fulfillment.action.required.reason', string='Action Required Reason')
