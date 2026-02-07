from odoo import models, fields


class CgsOrderConfirmWizard(models.TransientModel):
    _name = 'cgs.order.confirm.wizard'
    _inherit = 'cgs.order.action.base'
    _description = 'Order Confirm Wizard'

    is_suppress_ar_send = fields.Boolean(string='Send Notification for Automated Annual Report Orders', default=True,
                                         help='If selected this field will tell the system to send an email with a link'
                                              ' to the Governance Collector application.  If you are confirming orders '
                                              'for which share a primary contact, it may be better to send this '
                                              'information manually so that the customer does not recieve '
                                              'multiple emails.')

    def action_confirm_quotes(self):
        order_ids = set(self.env.context.get('active_ids', []))
        processed_ids = set(self.env.context.get('processed_ids', []))
        pending_orders = self.env['sale.order'].browse(order_ids - processed_ids)
        # Check only the first time
        if not processed_ids:
            self._validate_selections(pending_orders)
        res = {'type': 'ir.actions.act_window_close'}
        if pending_orders:
            pending_orders[0].with_context(is_suppress_ar_send=not self.is_suppress_ar_send).action_confirm()
            processed_ids.add(pending_orders[0].id)
            res['context'] = {
                'processed_ids': list(processed_ids),
                'execution_info': {
                    'unfinished': len(pending_orders) > 1,
                    'progress': len(processed_ids)/len(order_ids),
                    'progress_report': f"{len(processed_ids)}/{len(order_ids)}",
                }
            }
        return res
