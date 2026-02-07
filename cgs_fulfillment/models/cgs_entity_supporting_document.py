from odoo import models, fields


class EntitySupportingDocument(models.Model):
    _inherit = 'cgs.entity.supporting.document'

    fulfillment_workflow_id = fields.Many2one(comodel_name='cgs.fulfillment.workflow')
