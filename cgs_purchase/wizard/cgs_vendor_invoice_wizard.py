from odoo import fields, models


class CgsVendorInvoiceWizard(models.TransientModel):
    _name = "cgs.vendor.invoice.wizard"
    _description = "Create invoice for vendor"
    vendor = fields.Many2one('res.partner', domain=[('cgs_type', '=', 'vendor')], required=True)
    vendor_invoice_number = fields.Char(string='Vendor Invoice Number', required=True)
    invoice_total = fields.Float(string='Invoice Total', required=True)
    invoice_date = fields.Date(string='Invoice Date', required=True)
    invoice_due_date = fields.Date(string='Invoice Due Date', required=True)
    def action_next(self):
        context = {
            'vendor': self.vendor.id,
            'vendor_invoice_number': self.vendor_invoice_number,
            'invoice_total': self.invoice_total,
            'invoice_date': self.invoice_date,
            'invoice_due_date': self.invoice_due_date,
            'is_vendor_bill_wizard': True,
            'billed_line_ids': self.env['account.move']._get_billed_line_ids(self.vendor.id)
        }
        return {
            'name': 'Invoice Lines',
            'view_mode': 'form',
            'view_type': 'form',
            'res_model': 'cgs.vendor.invoice.lines',
            'type': 'ir.actions.act_window',
            'target': 'new',
            'context': context
        }


class CgsVendorInvoiceLines(models.TransientModel):
    _name = "cgs.vendor.invoice.lines"
    _description = "Select lines to be invoiced for vendor"
    sale_order_line_ids = fields.Many2many('sale.order.line')
    vendor_fee_message = fields.Text(default="If the Vendor Service Fee is zero, confirm that the Vendor Price List is configured properly.", readonly=True)
    order_line_message = fields.Text(default="If an order line item is missing, check if it's assigned to the correct vendor or not assigned to a bill.", readonly=True)

    def action_generate_bill(self):
        if self._context.get('is_vendor_bill_wizard'):
            invoice_total = self._context.get('invoice_total')
            invoice = self.env['account.move'].create({
                'partner_id': self._context.get('vendor'),
                'invoice_date': self._context.get('invoice_date'),
                'move_type': 'in_invoice',
                'invoice_date_due': self._context.get('invoice_due_date'),
                'ref': self._context.get('vendor_invoice_number'),
                'wizard_invoice_total': invoice_total
            })
            invoice._create_and_set_price_on_invoice_lines(self.sale_order_line_ids)
        else:
            invoice = self.env['account.move'].search([('id', '=', self._context.get('active_id'))])
            invoice._create_and_set_price_on_invoice_lines(self.sale_order_line_ids)

        return {
            'name': invoice.name,
            'view_mode': 'form',
            'view_id': self.env.ref(
                'cgs_purchase.view_cgs_vendor_bill').id,
            'res_model': 'account.move',
            'res_id': invoice.id,
            'type': 'ir.actions.act_window',
            'target': 'current',
            'context': self._context
        }
