# -*- coding: utf-8 -*-
from odoo import fields, models


class ReportAccountSizeExcel(models.Model):
    _name = 'report.cgs_sales_report.account_size_excel'
    _inherit = 'report.report_xlsx.abstract'
    _description = 'Account Size Report Excel'

    def generate_xlsx_report(self, workbook, datas, obj):
        currency = self.env.company.currency_id
        if currency.position == 'after':
            money_string = '#,##0.%s ' % (
                    '0' * currency.decimal_places
            ) + '[${}]'.format(currency.symbol)
        else:
            money_string = '[${}]'.format(currency.symbol or '$') + ' #,##0.%s' % (
                    '0' * currency.decimal_places
            )

        sheet = workbook.add_worksheet()

        format1 = workbook.add_format({'font_size': 14, 'bottom': True, 'right': True, 'left': True, 'top': True,
                                       'align': 'center', 'bold': True, 'bg_color': '#bfbfbf', 'valign': 'vcenter'})
        format2 = workbook.add_format({'font_size': 11, 'align': 'left', 'right': True, 'left': True,
                                       'bottom': True, 'top': True, 'bold': True, 'bg_color': '#bfbfbf', 'text_wrap': True})
        format3 = workbook.add_format({'font_size': 11, 'align': 'right', 'right': True, 'left': True,
                                       'bottom': True, 'top': True, 'bold': True, 'bg_color': '#bfbfbf', 'text_wrap': True})
        format4 = workbook.add_format({'font_size': 10, 'align': 'left', 'bold': False, 'right': True, 'left': True,
                                       'bottom': True, 'top': True})
        format5 = workbook.add_format({'font_size': 10, 'align': 'right', 'bold': False, 'right': True, 'left': True,
                                       'bottom': True, 'top': True})
        format6 = workbook.add_format({'font_size': 10, 'align': 'right', 'bold': False, 'right': True, 'left': True,
                                       'bottom': True, 'top': True, 'num_format': money_string})

        sheet.set_row(0, 40)
        sheet.set_row(4, 30)
        sheet.set_column(0, 7, 15)
        sheet.set_column(3, 5, 10)

        sheet.merge_range('A1:H1', 'account_size Report', format1)
        sheet.write('B3', 'Start Date: ', format3)
        sheet.write('C3', fields.Date.to_string(obj.start_date) if obj.start_date else '', format2)
        sheet.write('E3', 'End Date: ', format3)
        sheet.write('F3', fields.Date.to_string(obj.end_date) if obj.end_date else '', format2)

        sheet.write('A5', 'Account Name', format2)
        sheet.write('B5', 'Account Type', format2)
        sheet.write('C5', 'Create Date', format2)
        sheet.write('D5', 'Active RA Units', format2)
        sheet.write('E5', 'Active AR Units', format3)
        sheet.write('F5', 'Active RA Units or AR Units', format3)
        sheet.write('G5', 'Total Profit', format3)
        sheet.write('H5', 'Total Invoiced', format3)
        row = 5
        for account in obj.get_partner_ids():
            sheet.write(row, 0, account.display_name, format4)
            sheet.write(row, 1, account.size, format4)
            sheet.write(row, 2, fields.Date.to_string(account.create_date), format4)
            sheet.write(row, 3, account.uum_count, format5)
            sheet.write(row, 4, account.ar_unit_count, format5)
            sheet.write(row, 5, account.managed_unit_count, format5)
            sheet.write(row, 6, account.profit, format6)
            sheet.write(row, 7, account.total_invoiced, format6)
            row += 1
