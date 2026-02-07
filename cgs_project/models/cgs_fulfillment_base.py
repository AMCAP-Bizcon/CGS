from odoo import models, fields

class CgsFulfillmentBase(models.AbstractModel):
    _inherit = 'cgs.fulfillment.base'

    project_id = fields.Many2one(related='parent_id.project_id')
