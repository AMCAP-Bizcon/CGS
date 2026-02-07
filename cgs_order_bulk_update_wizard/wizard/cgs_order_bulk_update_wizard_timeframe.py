from odoo import api, fields, models
from odoo.addons.cgs.const import TIMEFRAME_SELECTION


class CgsOrderBulkUpdateWizardTimeframe(models.TransientModel):
    _name = "cgs.order.bulk.update.wizard.timeframe"
    _inherit = "cgs.order.bulk.update.wizard.base"
    _description = "Update UCC time frame"

    timeframe = fields.Selection(selection=TIMEFRAME_SELECTION, string='Timeframe')

    def action_done(self):
        for line in self.wizard_id.order_lines_wizard_id.order_line_ids:
            line.search_timeframe = self.timeframe

    def action_previous(self):
        return self.wizard_id._navigate_order_lines()
