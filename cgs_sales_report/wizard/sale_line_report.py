# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from datetime import date, timedelta
import xlsxwriter
import base64
import io


class SalerLineReport(models.TransientModel):
    _name = "sale.line.report"
    _description = "Sale Line Report"

    date_from = fields.Date(string='Start Date', required=True, default=date.today().replace(day=1) - timedelta(days=0))
    date_to = fields.Date(string='End Date', required=True, default=fields.Date.today)

    def sales_report_export(self):
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {"in_memory": True})
        sheet = workbook.add_worksheet('Sales')


        sheet.set_column(0, 0, 10)
        sheet.set_column(1, 1, 20)
        sheet.set_column(2, 2, 20)
        sheet.set_column(3, 3, 20)
        sheet.set_column(4, 4, 35)
        sheet.set_column(5, 5, 18)
        sheet.set_column(6, 6, 18)
        sheet.set_column(7, 7, 18)
        sheet.set_column(8, 8, 18)
        sheet.set_column(9, 9, 15)
        sheet.set_column(10, 10, 15)
        sheet.set_column(11, 11, 15)
        sheet.set_column(12, 12, 15)
        sheet.set_column(13, 13, 15)
        sheet.set_column(14, 14, 15)
        sheet.set_column(15, 15, 15)

        row = 0
        sheet.write(row, 0, 'No.')
        sheet.write(row, 1, 'Account Number')
        sheet.write(row, 2, 'Account Name')
        sheet.write(row, 3, 'Order Date')
        sheet.write(row, 4, 'Order Number')
        sheet.write(row, 5, 'Invoice Number')
        sheet.write(row, 6, 'Service')
        sheet.write(row, 7, 'Jurisdiction')
        sheet.write(row, 8, 'Filing Speed')
        sheet.write(row, 9, 'Item Number')
        sheet.write(row, 10, 'Fulfillment Status')
        sheet.write(row, 11, 'Quantity')
        sheet.write(row, 12, 'Service Fee')
        sheet.write(row, 13, 'Cost')
        sheet.write(row, 14, 'Quantity Invoiced')
        sheet.write(row, 15, 'Unit Price')
        sheet.write(row, 16, 'Discount')
        sheet.write(row, 17, 'Total')
        row += 1

        saleLine = self.env['sale.order.line'].search([
            ('order_id.date_order', '>=', self.date_from),
            ('order_id.date_order', '<=', self.date_to),
            ('order_id.state', '=', 'sale'),
            ('product_id', '!=', False),
            ], order='order_id desc')

        count = 1
        for rec in saleLine:
            sheet.write(row, 0, count)
            sheet.write(row, 1, rec.order_id.ordered_for_id.number if rec.order_id.ordered_for_id.number else '')
            sheet.write(row, 2, rec.order_id.ordered_for_id.name)
            sheet.write(row, 3, str(rec.order_id.date_order))
            sheet.write(row, 4, rec.order_id.name)
            sheet.write(row, 5, ', '.join([inv.name for inv in rec.order_id.invoice_ids]))
            sheet.write(row, 6, rec.product_id.name)
            sheet.write(row, 7, rec.jurisdiction_id.name if rec.jurisdiction_id else '')
            sheet.write(row, 8, rec.filing_speed_id.name if rec.filing_speed_id else '')
            sheet.write(row, 9, rec.item_number)
            sheet.write(row, 10, rec.fulfillment_status if rec.fulfillment_status else '')
            sheet.write(row, 11, rec.product_uom_qty)
            sheet.write(row, 12, rec.service_fee * rec.product_uom_qty)
            sheet.write(row, 13, rec.cost * rec.product_uom_qty)
            sheet.write(row, 14, rec.qty_invoiced)
            sheet.write(row, 15, rec.price_unit)
            sheet.write(row, 16, rec.discount)
            sheet.write(row, 17, rec.price_total)
            count += 1
            row += 1

        # row += 1
        # sheet.write(row, 0, 'Total')
        # sheet.write(row, 1, '')
        # sheet.write(row, 2, '')
        # sheet.write(row, 3, '')
        # sheet.write(row, 4, '')
        # sheet.write(row, 5, '')
        # sheet.write(row, 6, '')
        # sheet.write(row, 7, '')
        # sheet.write(row, 8, '')
        # sheet.write(row, 9, sum(saleLine.mapped('product_uom_qty')))
        # sheet.write(row, 10, sum(saleLine.mapped('service_fee')) * sum(saleLine.mapped('product_uom_qty')))
        # sheet.write(row, 11, sum(saleLine.mapped('cost')) * sum(saleLine.mapped('product_uom_qty')))
        # sheet.write(row, 12, sum(saleLine.mapped('qty_invoiced')))
        # sheet.write(row, 13, sum(saleLine.mapped('price_unit')))
        # sheet.write(row, 14, sum(saleLine.mapped('discount')))
        # sheet.write(row, 15, sum(saleLine.mapped('price_total')))

        workbook.close()
        export = base64.b64encode(output.getvalue())
        saleLineExport =self.env['sale.line.report.export'].create({'excel_download':export, 'name':'Sales_Report.xlsx'})

        return {
                'name': _('Download'),
                'view_type': 'form',
                'view_mode': 'form',
                'res_model': 'sale.line.report.export',
                'res_id': saleLineExport.id,
                'view_id': self.env.ref('cgs_sales_report.sale_line_eport_form_view').id,
                'type': 'ir.actions.act_window',
                'target': 'new',
            }


class SaleLineReportExport(models.TransientModel):
    _name = 'sale.line.report.export'
    _description = 'Sale Line Export Report'

    excel_download = fields.Binary('Download Excel', readonly=True)
    name = fields.Char('File Name', readonly=True)
