from odoo import fields, models


class CgsFulfillmentUpdateUccSearchResultsWizard(models.TransientModel):
    _name = 'cgs.fulfillment.update.ucc.search.results'
    _description = 'Update Search Result'

    def action_update_ucc_search_result(self):
        selected_items = self.env['cgs.fulfillment.workflow'].browse(
            self._context.get('active_ids', [])
        )
        for item in selected_items:
            if item.subtask_model == 'cgs.fulfillment.ucc':
                item.write({'ucc_regarding_result': 'Clear'})

        return {
            'name': 'Message',
            'view_mode': 'form',
            'res_model': 'cgs.fulfillment.update.ucc.search.results.message',
            'type': 'ir.actions.act_window',
            'target': 'new',
            'context': {
                'default_name': f"Search results of all selected UCC fulfillment items are updated to Clear"
            }
        }


class PopupMessage(models.TransientModel):
    _name = 'cgs.fulfillment.update.ucc.search.results.message'
    name = fields.Char('Message')
