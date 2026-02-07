from odoo import models


class CgsOrderCancelWizard(models.TransientModel):
    _name = 'cgs.order.cancel.wizard'
    _inherit = 'cgs.order.action.base'
    _description = 'Order Cancel Wizard'

    def action_cancel_quotes(self):
        selected_orders = self.env['sale.order'].browse(
            self._context.get('active_ids', [])
        )

        self._validate_selections(selected_orders)

        for order in selected_orders:
            order._action_cancel()

        return {'type': 'ir.actions.act_window_close'}
