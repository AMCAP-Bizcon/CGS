from odoo import models, fields


class CgsOrderBulkUpdateWizardBase(models.TransientModel):
    _name = 'cgs.order.bulk.update.wizard.base'
    _description = 'Order Bulk Update Wizard Base'

    wizard_id = fields.Many2one('cgs.order.bulk.update.wizard', required=True, ondelete='cascade')