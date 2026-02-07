from odoo import fields, models
from odoo.addons.cgs_order_wizard.const import ORDER_TEMPLATE_OTHER

class CgsOrderWizardSummary(models.TransientModel):
    _name = 'cgs.order.wizard.summary'
    _inherit = 'cgs.order.wizard.base'
    _description = 'Summary'

    state = fields.Selection(default='summary')

    def action_previous(self):
        if self.wizard_id.order_template == ORDER_TEMPLATE_OTHER:
            return self.wizard_id._navigate_configuration()
        else:
            return self.wizard_id._navigate_boats()
