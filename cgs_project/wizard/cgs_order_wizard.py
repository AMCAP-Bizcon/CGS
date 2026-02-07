from odoo import models


class CgsOrderWizard(models.TransientModel):
    _inherit = 'cgs.order.wizard'

    def create_quote(self):
        vals = {
            'project_id': self.entity_wizard_id.project_id.id or None
        }
        return super(CgsOrderWizard, self).create_quote(additional_vals=vals)
