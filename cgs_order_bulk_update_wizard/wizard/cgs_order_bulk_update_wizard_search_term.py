from odoo import api, fields, models


class CgsOrderBulkUpdateWizardSearchTerm(models.TransientModel):
    _name = "cgs.order.bulk.update.wizard.search_term"
    _inherit = "cgs.order.bulk.update.wizard.base"
    _description = "Update UCC search term"

    search_term = fields.Char(string='Search Term')
    search_reference = fields.Char(string='Search Reference')

    def action_done(self):
        for line in self.wizard_id.order_lines_wizard_id.order_line_ids:
            line.search_term = self.search_term
            line.search_reference = self.search_reference

    def action_previous(self):
        return self.wizard_id._navigate_order_lines()
