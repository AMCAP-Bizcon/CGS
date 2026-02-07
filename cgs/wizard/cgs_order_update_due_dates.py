from odoo import fields, models, _

class CgsDueDatesWizard(models.TransientModel):
    _name = 'cgs.order.update.due.dates'
    _description = 'Update Due Dates'


    due_date = fields.Date(string='Due Date', required=True)


    def action_update_due_dates(self):
        selected_orders = self.env['sale.order'].browse(
            self._context.get('active_ids', [])
        )
        orders_without_AR_filings = 0
        fulfillment_items_updated = 0

        for order in selected_orders:
            is_ar_filing_present = False
            for order_line in order.order_line:
                product = order_line.product_template_id
                if order_line.display_type != 'line_section' and order_line.product_uom_qty > 0 and \
                        ( product._is_ar_from_subs() or product._is_ar_one_time() ):
                    order_line.write({'due_date': self.due_date})
                    is_ar_filing_present = True
                    fulfillment_items_updated += 1
            if not is_ar_filing_present:
                orders_without_AR_filings += 1

        return {
            'name': 'Message',
            'view_mode': 'form',
            'res_model': 'cgs.order.update.due.dates.message',
            'type': 'ir.actions.act_window',
            'target': 'new',
            'context': {
                'default_name': f"Bulk Update of Due Dates Completed, AR Filing fulfillment items updated: {fulfillment_items_updated}, "
                                f"Orders not updated (no AR filings found): {orders_without_AR_filings}"
            }
        }



class PopupMessage(models.TransientModel):
    _name = 'cgs.order.update.due.dates.message'

    name = fields.Char('Message')

