from odoo import api, models, fields


class CustomerAccountLines(models.Model):
    _inherit = 'customer.account.line'
    _description = 'Customer Account Lines'

    order_name = fields.Char('Order #', compute='_compute_order_details')
    invoice_ref = fields.Char('Reference', compute='_compute_order_details')
    portal_url = fields.Char('Portal Url', compute='_compute_order_details')
    entity_name = fields.Char('Entity', compute='_compute_order_details')
    matter_number = fields.Char('Matter Number', compute='_compute_order_details')

    def _compute_order_details(self):
        for line in self:

            invoice = line.invoice_id
            order_ids = invoice.line_ids.mapped('sale_line_ids.order_id')

            line.invoice_ref = invoice.name
            line.order_name = ', '.join(order_ids.mapped('name'))
            line.entity_name = ', '.join(order_ids.mapped('entity_id').mapped('name'))
            matter_numbers = order_ids.mapped('matter_number')
            matter_numbers = filter(None, matter_numbers)
            line.matter_number = ', '.join(matter_numbers) if matter_numbers else ''
            # line.matter_number =  ''
            # line.entity_name = order_ids.entity_id.name
            # line.matter_number = order_ids.matter_number

            if invoice.move_type == 'out_invoice':
                line.portal_url = invoice.get_portal_url()
            else:
                line.portal_url = None
                if line.amount < 0:
                    line.invoice_ref = 'Credit'
