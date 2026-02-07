from odoo import models, fields, api, _
from datetime import date, timedelta
import xlsxwriter
import logging
import base64
import io

_logger = logging.getLogger(__name__)


class CgsPartnerInvoiceReport(models.TransientModel):
    _name = "cgs.partner.invoice.report"
    _description = "CGS Partner Invoice Report"

    partner_id = fields.Many2one('res.partner', string='Account', required=True,
                                 domain=[('cgs_type', '=', 'account'), ('parent_id', '=', False)])
    invoice_status = fields.Selection(selection=[
        ('posted', 'Posted'),
        ('draft', 'Draft'),
        ('not_invoiced', 'Not Invoiced'),
        ('all', 'All'),
    ], default='posted', required=True)

    date_from = fields.Date(string='Start Date', required=True, default=date.today().replace(day=1) - timedelta(days=0))
    date_to = fields.Date(string='End Date', required=True, default=fields.Date.today)

    def partner_invoice_report_export(self):
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {"in_memory": True})
        bold = workbook.add_format({'bold': True, 'text_wrap': True})
        bold_center_align = workbook.add_format({'bold': True, 'align': 'center', 'text_wrap': True})
        bold_right_align = workbook.add_format({'bold': True, 'align': 'right', 'text_wrap': True})
        left_align = workbook.add_format({'align': 'left'})
        date_left_align = workbook.add_format({'align': 'left'})
        date_left_align.set_num_format(15)  # Date format d-mmm-yy
        center_align = workbook.add_format({'align': 'center', 'text_wrap': True})
        money = workbook.add_format({})
        money.set_num_format(7)  # Currency format
        money_center_align = workbook.add_format({'align': 'center'})
        money_center_align.set_num_format(7)  # Currency format
        money_right_align = workbook.add_format({'align': 'right'})
        money_right_align.set_num_format(7)  # Currency format
        totals_center_align = workbook.add_format({'bold': True, 'top': 1, 'align': 'center'})
        money_totals_center_align = workbook.add_format({'align': 'center', 'bold': True, 'top': 1})
        money_totals_center_align.set_num_format(7)  # Currency format
        money_totals_right_align = workbook.add_format({'align': 'right', 'bold': True, 'top': 1})
        money_totals_right_align.set_num_format(7)  # Currency format
        accounting = workbook.add_format({})
        accounting.set_num_format(44)  # Accounting format
        accounting_totals = workbook.add_format({'bold': True, 'top': 1})
        accounting_totals.set_num_format(44)  # Accounting format

        sales = self.env['sale.order'].search([
          ('fulfillment_status_updated_timestamp', '>=', self.date_from),
          ('fulfillment_status_updated_timestamp', '<=', self.date_to),
          ('partner_id.parent_id', '=', self.partner_id.id),
          ('external_status', '=', 'Complete'),
        ], order='fulfillment_status_updated_timestamp desc')

        invoices = set(sales.invoice_ids)

        # Completed Orders - Tab for each invoice
        if self.invoice_status != 'not_invoiced':  # all selections except not_invoiced include completed and cancelled
            for invoice in invoices:
                # use invoice "date" not "invoice_date" column because invoice_date is null when invoice is draft
                if ((invoice.state == self.invoice_status or self.invoice_status == 'all')
                        and invoice.state != 'cancel'
                        and (self.date_from <= invoice.date if invoice.date else False)):

                    # Sheet - Completed Orders

                    if invoice.state == 'posted':
                        tab_name = f'Complete - {invoice.name}'
                    else:
                        tab_name = f'Draft - {invoice.id}'
                    complete_sheet = workbook.add_worksheet(f'{tab_name}')

                    # Set column widths
                    complete_sheet.set_column(0, 0, 24)
                    complete_sheet.set_column(1, 1, 19)
                    complete_sheet.set_column(2, 2, 18)
                    complete_sheet.set_column(3, 3, 28)
                    complete_sheet.set_column(4, 4, 42)
                    complete_sheet.set_column(5, 5, 18)
                    complete_sheet.set_column(6, 6, 30)
                    complete_sheet.set_column(7, 7, 12)
                    complete_sheet.set_column(8, 8, 12)
                    complete_sheet.set_column(9, 9, 12)
                    complete_sheet.set_column(10, 10, 12)
                    complete_sheet.set_column(11, 11, 12)
                    complete_sheet.set_column(12, 12, 19)

                    # Set Column Headers - Summary
                    complete_sheet.write(0, 0, 'Invoice Period', bold)
                    complete_sheet.write(0, 1, f'{self.date_from.strftime("%d-%b-%y")} to {self.date_to.strftime("%d-%b-%y")}', bold)
                    complete_sheet.write(1, 0, 'Invoice Number', bold)
                    invoice_number = invoice.name if invoice.state == 'posted' else f'DRAFT (* {invoice.id})'
                    complete_sheet.write(1, 1, f'{invoice_number}', bold)

                    complete_sheet.write(3, 0, 'Product', bold)
                    complete_sheet.write(3, 1, 'Count Orders', bold_center_align)
                    complete_sheet.write(3, 2, 'Service Fees', bold_right_align)
                    complete_sheet.write(3, 3, 'State Fees', bold_right_align)
                    complete_sheet.write(3, 4, 'Total Fees ($)', bold_right_align)
                    complete_sheet.write(3, 5, 'Discounts', bold_right_align)
                    complete_sheet.write(3, 6, 'Total Fees after Discounts ($)', bold_right_align)

                    # include all orders in invoice, not just completed in the date range
                    invoice_sale_orders = set(invoice.invoice_line_ids.sale_line_ids.order_id)

                    # calculate summary values
                    product_summary = []
                    products = {}
                    row = 4
                    state_fee_order_count_total = 0
                    for sale in invoice_sale_orders:
                        if sale.state != 'cancel' and invoice.id in sale.invoice_ids.ids:
                            order_has_state_fee = False
                            for line in sale.order_line:
                                if invoice in set(line.invoice_lines.move_id) and line.product_uom_qty > 0:
                                    if line.product_id.name == 'Formation':
                                        entity_type_name = ''
                                        for t in line.product_id.product_template_variant_value_ids:
                                            if t.attribute_id.name == 'Entity Type':
                                                entity_type_name = f' {t.name}'
                                        name = f'{line.product_id.name}{entity_type_name}'
                                    else:
                                        name = line.product_id.name
                                    qty = line.product_uom_qty
                                    state_fee = (line.base_cost + line.expedite_cost) * qty
                                    product_fee = line.service_fee * qty
                                    discount = line.discount
                                    if state_fee > 0:
                                        order_has_state_fee = True
                                    if name in products:
                                        product_summary[products[name]]['count'] += qty
                                        product_summary[products[name]]['state_fee'] += state_fee
                                        product_summary[products[name]]['product_fee'] += product_fee
                                        product_summary[products[name]]['discount'] += discount
                                    else:
                                        products[name] = len(product_summary)
                                        product_summary.append(
                                            {'count': 1, 'state_fee': state_fee, 'product_fee': line.service_fee,
                                             'discount': line.discount})
                            if order_has_state_fee:
                                state_fee_order_count_total += 1

                    column_total_start_row = row+1
                    for product in products:
                        if product_summary[products[product]]['product_fee'] > 0 or product_summary[products[product]]['state_fee'] > 0:
                            complete_sheet.write(row, 0, product)
                            complete_sheet.write(row, 1, product_summary[products[product]]['count'], center_align)
                            complete_sheet.write(row, 2, product_summary[products[product]]['product_fee'], money_right_align)
                            complete_sheet.write(row, 3, product_summary[products[product]]['state_fee'], money_right_align)
                            complete_sheet.write(row, 4, f'=C{row+1} + D{row+1}', money_right_align)
                            complete_sheet.write(row, 5, product_summary[products[product]]['discount'], money_right_align)
                            complete_sheet.write(row, 6, f'=C{row+1} + D{row+1} - F{row+1}', money_right_align)
                            row += 1

                    complete_sheet.write(row, 0, 'Total', bold)  # Column total for Order Count
                    complete_sheet.write(row, 1, f'=sum(B{column_total_start_row}:B{row})', totals_center_align)  # Column total for Order Count
                    complete_sheet.write(row, 2, f'=sum(C{column_total_start_row}:C{row})', money_totals_right_align)  # Column total for Service Fees
                    complete_sheet.write(row, 3, f'=sum(D{column_total_start_row}:D{row})', money_totals_right_align)  # Column total for State Fees
                    complete_sheet.write(row, 4, f'=sum(E{column_total_start_row}:E{row})', money_totals_right_align)  # Column total for Total Fees
                    complete_sheet.write(row, 5, f'=sum(F{column_total_start_row}:F{row})', money_totals_right_align)  # Column total for Discounts
                    complete_sheet.write(row, 6, f'=sum(G{column_total_start_row}:G{row})', money_totals_right_align)  # Column total for Total Fees after Discounts
                    row += 1

                    # Set Column Headers - List
                    row += 2
                    complete_sheet.write(row, 0, 'Date Order Received', bold)
                    complete_sheet.write(row, 1, 'Partner Order ID', bold)
                    complete_sheet.write(row, 2, 'Remote_Order_Id/CPU Order #', bold)
                    complete_sheet.write(row, 3, 'Entity Name', bold)
                    complete_sheet.write(row, 4, 'Business Address', bold)
                    complete_sheet.write(row, 5, 'Incorporation State', bold)
                    complete_sheet.write(row, 6, 'Jurisdiction', bold)
                    complete_sheet.write(row, 7, 'Product Ordered', bold)
                    complete_sheet.write(row, 8, 'Quantity', bold_center_align)
                    complete_sheet.write(row, 9, 'Product Cost', bold)
                    complete_sheet.write(row, 10, 'State Fee', bold)
                    complete_sheet.write(row, 11, 'Discount', bold)
                    complete_sheet.write(row, 12, 'Date Order Completed', bold)
                    row += 1
                    column_total_start_row = row+1
                    for sale in invoice_sale_orders:
                        if sale.state != 'cancel' and invoice.id in sale.invoice_ids.ids:
                            for line in sale.order_line:
                                if (invoice in set(line.invoice_lines.move_id)
                                        and line.product_uom_qty > 0
                                        and line.display_type != 'line_section'):  # don't display summary header rows
                                    qty = line.product_uom_qty
                                    complete_sheet.write(row, 0, sale.date_order, date_left_align)
                                    complete_sheet.write(row, 1, sale.matter_number if sale.matter_number else '', left_align)  # Partner Order ID
                                    complete_sheet.write(row, 2, sale.name)
                                    complete_sheet.write(row, 3, sale.entity_id.name)
                                    complete_sheet.write(row, 4, sale.entity_id.principal_address._display_address(without_company=True).replace('\n\n', '\n') if sale.entity_id.principal_address else '')
                                    complete_sheet.write(row, 5, sale.entity_id.domestic_jurisdiction_id.name if sale.entity_id.domestic_jurisdiction_id else '')
                                    complete_sheet.write(row, 6, line.jurisdiction_id.name if line.jurisdiction_id else '')
                                    complete_sheet.write(row, 7, line.product_id.name)
                                    complete_sheet.write(row, 8, qty, center_align)
                                    complete_sheet.write(row, 9, line.service_fee * qty, accounting)  # Product Cost == Service Fee
                                    complete_sheet.write(row, 10, (line.base_cost + line.expedite_cost) * qty, accounting)  # State Fee
                                    complete_sheet.write(row, 11, line.discount, accounting)  # Discount
                                    complete_sheet.write(row, 12, line.fulfillment_status_updated_timestamp if line.fulfillment_status_updated_timestamp else '', date_left_align)
                                    row += 1

                    complete_sheet.write(row, 8, f'=sum(I{column_total_start_row}:I{row})', totals_center_align)  # Quantity
                    complete_sheet.write(row, 9, f'=sum(J{column_total_start_row}:J{row})', accounting_totals)  # Column total for Product Cost
                    complete_sheet.write(row, 10, f'=sum(K{column_total_start_row}:K{row})', accounting_totals)  # Column total for State Fees
                    complete_sheet.write(row, 11, f'=sum(L{column_total_start_row}:L{row})', accounting_totals)  # Column total for Discount


            # Sheet - Cancelled Lines

            cancelled_workflow = self.env['cgs.fulfillment.workflow'].search([
                ('status', '=', 'cancelled'),
                ('status_updated_timestamp', '>=', self.date_from),
                ('status_updated_timestamp', '<=', self.date_to),
                ('order_id.partner_id.parent_id', '=', self.partner_id.id),
            ], order='status_updated_timestamp desc')

            cancelled_sheet = workbook.add_worksheet('Cancelled')

            # Set Column Headers - Cancelled
            cancelled_sheet.write(0, 0, 'Date Order Received', bold)
            cancelled_sheet.write(0, 1, 'Remote_Order_Id/CPU Order #', bold)
            cancelled_sheet.write(0, 2, 'Product Ordered', bold)
            cancelled_sheet.write(0, 3, 'Partner Order ID', bold)
            cancelled_sheet.write(0, 4, 'Entity Name', bold)
            cancelled_sheet.write(0, 5, 'Date Cancelled', bold)

            # Set column widths
            cancelled_sheet.set_column(0, 0, 12)
            cancelled_sheet.set_column(1, 1, 25)
            cancelled_sheet.set_column(2, 2, 30)
            cancelled_sheet.set_column(3, 3, 14)
            cancelled_sheet.set_column(4, 4, 21)
            cancelled_sheet.set_column(5, 5, 12)

            cancelled_row = 1
            for fulfillment in cancelled_workflow:
                # if fulfillment.order_line_id.display_type != 'line_section':  # don't display summary header rows
                cancelled_sheet.write(cancelled_row, 0, fulfillment.order_id.date_order, date_left_align)
                cancelled_sheet.write(cancelled_row, 1, fulfillment.order_id.name)
                cancelled_sheet.write(cancelled_row, 2, fulfillment.order_line_id.product_id.name)
                cancelled_sheet.write(cancelled_row, 3, fulfillment.order_id.matter_number if fulfillment.order_id.matter_number else '')
                cancelled_sheet.write(cancelled_row, 4, fulfillment.order_id.entity_id.name)
                cancelled_sheet.write(cancelled_row, 5, fulfillment.status_updated_timestamp, date_left_align)
                cancelled_row += 1

        # Sheet - Completed But Not Invoiced Orders

        # Include tab if "Not Invoiced", "Draft" or "All" is selected - "Posted" is sent to customer, so don't include
        # TODO: In the future, it may make sense to use a common function to construct Not Invoiced and Completed tabs
        if self.invoice_status in ('not_invoiced', 'draft', 'all'):
            not_invoiced_sheet_name = 'Not Invoiced'
            not_invoiced_sheet = workbook.add_worksheet(not_invoiced_sheet_name)

            # Set column widths
            not_invoiced_sheet.set_column(0, 0, 24)
            not_invoiced_sheet.set_column(1, 1, 19)
            not_invoiced_sheet.set_column(2, 2, 18)
            not_invoiced_sheet.set_column(3, 3, 28)
            not_invoiced_sheet.set_column(4, 4, 42)
            not_invoiced_sheet.set_column(5, 5, 18)
            not_invoiced_sheet.set_column(6, 6, 18)
            not_invoiced_sheet.set_column(7, 7, 30)
            not_invoiced_sheet.set_column(8, 8, 12) # Quantity
            not_invoiced_sheet.set_column(9, 9, 12) # Product Cost
            not_invoiced_sheet.set_column(10, 10, 12) # State Fee
            not_invoiced_sheet.set_column(11, 11, 12) # Discount
            not_invoiced_sheet.set_column(12, 12, 19) # Date Order Completed

            # Set Column Headers - Summary
            not_invoiced_sheet.write(0, 0, 'Invoice Period', bold)
            not_invoiced_sheet.write(0, 1, f'{self.date_from.strftime("%d-%b-%y")} to {self.date_to.strftime("%d-%b-%y")}', bold)
            not_invoiced_sheet.write(1, 0, 'Invoice Number', bold)
            not_invoiced_sheet.write(1, 1, 'NOT INVOICED', bold)

            not_invoiced_sheet.write(3, 0, 'Product', bold)
            not_invoiced_sheet.write(3, 1, 'Count Orders', bold_center_align)
            not_invoiced_sheet.write(3, 2, 'Service Fees', bold_right_align)
            not_invoiced_sheet.write(3, 3, 'State Fees', bold_right_align)
            not_invoiced_sheet.write(3, 4, 'Total Fees ($)', bold_right_align)
            not_invoiced_sheet.write(3, 5, 'Discounts', bold_right_align)
            not_invoiced_sheet.write(3, 6, 'Total Fees after Discounts ($)', bold_right_align)

            # calculate summary values
            product_summary = []
            products = {}
            row = 4
            state_fee_order_count_total = 0
            for sale in sales:
                if sale.state != 'cancel' and sale.invoice_status != 'invoiced':
                    order_has_state_fee = False
                    for line in sale.order_line:
                        if line.invoice_status != 'invoiced' and line.product_uom_qty > 0:
                            if line.product_id.name == 'Formation':
                                entity_type_name = ''
                                for t in line.product_id.product_template_variant_value_ids:
                                    if t.attribute_id.name == 'Entity Type':
                                        entity_type_name = f' {t.name}'
                                name = f'{line.product_id.name}{entity_type_name}'
                            else:
                                name = line.product_id.name
                            qty = line.product_uom_qty
                            state_fee = (line.base_cost + line.expedite_cost) * qty
                            product_fee = line.service_fee * qty
                            discount = line.discount
                            if state_fee > 0:
                                order_has_state_fee = True
                            if name in products:
                                product_summary[products[name]]['count'] += qty
                                product_summary[products[name]]['state_fee'] += state_fee
                                product_summary[products[name]]['product_fee'] += product_fee
                                product_summary[products[name]]['discount'] += discount
                            else:
                                products[name] = len(product_summary)
                                product_summary.append(
                                    {'count': qty, 'state_fee': state_fee, 'product_fee': product_fee,
                                     'discount': discount})
                    if order_has_state_fee:
                        state_fee_order_count_total += 1

            column_total_start_row = row+1
            for product in products:
                if product_summary[products[product]]['product_fee'] > 0 or product_summary[products[product]]['state_fee'] > 0:
                    not_invoiced_sheet.write(row, 0, product)
                    not_invoiced_sheet.write(row, 1, product_summary[products[product]]['count'], center_align)
                    not_invoiced_sheet.write(row, 2, product_summary[products[product]]['product_fee'], money_right_align)
                    not_invoiced_sheet.write(row, 3, product_summary[products[product]]['state_fee'], money_right_align)
                    not_invoiced_sheet.write(row, 4, f'=C{row+1} + D{row+1}', money_right_align)
                    not_invoiced_sheet.write(row, 5, product_summary[products[product]]['discount'], money_right_align)
                    not_invoiced_sheet.write(row, 6, f'=C{row+1} + D{row+1} - F{row+1}', money_right_align)
                    row += 1

            not_invoiced_sheet.write(row, 0, 'Total', bold)  # Column total for Order Count
            not_invoiced_sheet.write(row, 1, f'=sum(B{column_total_start_row}:B{row})', totals_center_align)  # Column total for Order Count
            not_invoiced_sheet.write(row, 2, f'=sum(C{column_total_start_row}:C{row})', money_totals_right_align)  # Column total for Service Fees
            not_invoiced_sheet.write(row, 3, f'=sum(D{column_total_start_row}:D{row})', money_totals_right_align)  # Column total for State Fees
            not_invoiced_sheet.write(row, 4, f'=sum(E{column_total_start_row}:E{row})', money_totals_right_align)  # Column total for Total Fees
            not_invoiced_sheet.write(row, 5, f'=sum(F{column_total_start_row}:F{row})', money_totals_right_align)  # Column total for Discounts
            not_invoiced_sheet.write(row, 6, f'=sum(G{column_total_start_row}:G{row})', money_totals_right_align)  # Column total for Total Fees after Discounts
            row += 1

            # Set Column Headers - List
            row += 2
            header_row = row
            not_invoiced_sheet.write(row, 0, 'Date Order Received', bold)
            not_invoiced_sheet.write(row, 1, 'Partner Order ID', bold)
            not_invoiced_sheet.write(row, 2, 'Remote_Order_Id/CPU Order #', bold)
            not_invoiced_sheet.write(row, 3, 'Entity Name', bold)
            not_invoiced_sheet.write(row, 4, 'Business Address', bold)
            not_invoiced_sheet.write(row, 5, 'Incorporation State', bold)
            not_invoiced_sheet.write(row, 6, 'Jurisdiction', bold)
            not_invoiced_sheet.write(row, 7, 'Product Ordered', bold)
            not_invoiced_sheet.write(row, 8, 'Quantity', bold_center_align)
            not_invoiced_sheet.write(row, 9, 'Product Cost', bold)
            not_invoiced_sheet.write(row, 10, 'State Fee', bold)
            not_invoiced_sheet.write(row, 11, 'Discount', bold)
            not_invoiced_sheet.write(row, 12, 'Date Order Completed', bold)
            row += 1
            column_total_start_row = row+1

            for sale in sales:
                if sale.state != 'cancel' and sale.invoice_status != 'invoiced':
                    for line in sale.order_line:
                        if (line.invoice_status != 'invoiced'
                                and line.product_uom_qty > 0
                                and line.display_type != 'line_section'):  # don't display summary header rows
                            qty = line.product_uom_qty
                            not_invoiced_sheet.write(row, 0, sale.date_order, date_left_align)
                            not_invoiced_sheet.write(row, 1, sale.matter_number if sale.matter_number else '', left_align)  # Partner Order ID
                            not_invoiced_sheet.write(row, 2, sale.name)
                            not_invoiced_sheet.write(row, 3, sale.entity_id.name)
                            not_invoiced_sheet.write(row, 4, sale.entity_id.principal_address._display_address(without_company=True).replace('\n\n', '\n') if sale.entity_id.principal_address else '')
                            not_invoiced_sheet.write(row, 5, sale.entity_id.domestic_jurisdiction_id.name if sale.entity_id.domestic_jurisdiction_id else '')
                            not_invoiced_sheet.write(row, 6, line.jurisdiction_id.name if line.jurisdiction_id else '')
                            not_invoiced_sheet.write(row, 7, line.product_id.name)
                            not_invoiced_sheet.write(row, 8, qty, center_align)
                            not_invoiced_sheet.write(row, 9, line.service_fee * qty, accounting)  # Product Cost == Service Fee
                            not_invoiced_sheet.write(row, 10, (line.base_cost + line.expedite_cost) * qty, accounting)  # State Fee
                            not_invoiced_sheet.write(row, 11, line.discount, accounting)  # Discount
                            not_invoiced_sheet.write(row, 12, line.fulfillment_status_updated_timestamp if line.fulfillment_status_updated_timestamp else '', date_left_align)
                            row += 1

            # To avoid a circular reference error, when there are no data rows add a blank row
            if row == header_row + 1:
                row += 1
            not_invoiced_sheet.write(row, 8, f'=sum(I{column_total_start_row}:I{row})', totals_center_align)  # Quantity
            not_invoiced_sheet.write(row, 9, f'=sum(J{column_total_start_row}:J{row})', accounting_totals)  # Column total for Product Cost
            not_invoiced_sheet.write(row, 10, f'=sum(K{column_total_start_row}:K{row})', accounting_totals)  # Column total for State Fees
            not_invoiced_sheet.write(row, 11, f'=sum(L{column_total_start_row}:L{row})', accounting_totals)  # Column total for Discount


        # Done - close workbook and return file

        workbook.close()
        export = base64.b64encode(output.getvalue())
        partner_invoice_export = self.env['cgs.partner.invoice.report.export'].create(
            {'excel_download': export, 'name': 'Partner_Invoice_Report.xlsx'})

        return {
            'name': _('Download'),
            'view_type': 'form',
            'view_mode': 'form',
            'res_model': 'cgs.partner.invoice.report.export',
            'res_id': partner_invoice_export.id,
            'view_id': self.env.ref('cgs.partner_invoice_export_form_view').id,
            'type': 'ir.actions.act_window',
            'target': 'new',
        }


class CgsPartnerInvoiceReportExport(models.TransientModel):
    _name = 'cgs.partner.invoice.report.export'
    _description = 'CGS Partner Invoice Export Report'

    excel_download = fields.Binary('Download Excel', readonly=True)
    name = fields.Char('File Name', readonly=True)
