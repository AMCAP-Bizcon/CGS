from odoo import models, fields


class CgsFulfillmentWorkflowResubmitLog(models.Model):
    _name = 'cgs.fulfillment.workflow.resubmit.logs'
    _description = 'Fulfillment workflow automation resubmit logs'
    _order = 'create_date desc'

    fulfillment_id = fields.Many2one('cgs.fulfillment.workflow', readonly=True)
    automation_status = fields.Char()
    fulfillment_status = fields.Char()
