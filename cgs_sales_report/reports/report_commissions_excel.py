# -*- coding: utf-8 -*-
from odoo import models


class ReportCommissionsExcel(models.Model):
    _name = 'report.cgs_sales_report.commissions_excel'
    _inherit = 'report.report_xlsx.abstract'
    _description = 'Commissions Report Excel'

    def generate_xlsx_report(self, workbook, data, obj):
        report_obj = self.env['report.cgs_sales_report.report_commissions']
        data = data.get('form', {})
        currency = self.env.company.currency_id
        if currency.position == 'after':
            money_string = '#,##0.%s ' % (
                    '0' * currency.decimal_places
            ) + '[${}]'.format(currency.symbol)
        else:
            money_string = '[${}]'.format(currency.symbol or '$') + ' #,##0.%s' % (
                    '0' * currency.decimal_places
            )

        docs, lines = report_obj._get_partner_sale_lines(data)
        sheet = workbook.add_worksheet()

        format1 = workbook.add_format({'font_size': 14, 'bottom': True, 'right': True, 'left': True, 'top': True,
                                       'align': 'center', 'bold': True, 'bg_color': '#bfbfbf', 'valign': 'vcenter'})
        format2 = workbook.add_format({'font_size': 11, 'align': 'left', 'right': True, 'left': True,
                                       'bottom': True, 'top': True, 'bold': True, 'bg_color': '#bfbfbf', 'text_wrap': True})
        format3 = workbook.add_format({'font_size': 11, 'align': 'right', 'right': True, 'left': True,
                                       'bottom': True, 'top': True, 'bold': True, 'bg_color': '#bfbfbf', 'text_wrap': True})
        format4 = workbook.add_format({'font_size': 10, 'align': 'left', 'bold': True, 'right': True, 'left': True,
                                       'bottom': True, 'top': True})
        format5 = workbook.add_format({'font_size': 10, 'align': 'right', 'bold': True, 'right': True, 'left': True,
                                       'bottom': True, 'top': True, 'num_format': money_string})
        format6 = workbook.add_format({'font_size': 10, 'align': 'left', 'bold': False, 'right': True, 'left': True,
                                       'bottom': True, 'top': True})
        format7 = workbook.add_format({'font_size': 10, 'align': 'right', 'bold': False, 'right': True, 'left': True,
                                       'bottom': True, 'top': True, 'num_format': money_string})

        sheet.set_row(0, 40)
        sheet.set_row(4, 30)
        sheet.set_column(0, 0, 10)
        sheet.set_column(1, 6, 15)
        sheet.set_column(3, 3, 10)

        sheet.merge_range('A1:G1', 'Commissions Report', format1)
        if data.get('fiscal_year'):
            sheet.write('B3', 'Fiscal Year: ', format3)
            sheet.write('C3', data['fiscal_year'], format2)
        if data.get('quarter'):
            sheet.write('E3', 'Quarter: ', format3)
            sheet.write('F3', data['quarter'], format2)

        sheet.write('A5', 'Employee ID', format2)
        sheet.write('B5', 'Employee First Name', format2)
        sheet.write('C5', 'Employee Last Name', format2)
        sheet.write('D5', 'Sale Team', format2)
        sheet.write('E5', 'Salesperson Commission', format3)
        sheet.write('F5', 'Team Leads Commission', format3)
        sheet.write('G5', 'Total Commissions', format3)
        row = 5
        for team_data in lines:
            team = team_data['team']
            if team.user_id or team_data['commission']:
                sheet.write(row, 0, "", format4)
                sheet.write(row, 1, team.user_id.first_name or team.user_id.name, format4)
                sheet.write(row, 2, team.user_id.last_name if team.user_id.first_name else "", format4)
                sheet.write(row, 3, team.display_name, format4)
                sheet.write(row, 4, team_data['commission'], format5)
                sheet.write(row, 5, team_data['lead_commission'], format5)
                sheet.write(row, 6, team_data['lead_total_commission'], format5)
                row+=1
            for line in team_data['members']:
                user = line['user']
                sheet.write(row, 0, '', format6)
                sheet.write(row, 1, user.first_name or user.name, format6)
                sheet.write(row, 2, user.last_name if user.first_name else "", format6)
                sheet.write(row, 3, team.display_name, format6)
                sheet.write(row, 4, line['commission'], format7)
                sheet.write(row, 5, 0.00, format7)
                sheet.write(row, 6, line['commission'], format7)
                row += 1
            sheet.write(row, 0, '', format4)
            sheet.write(row, 1, 'TEAM TOTAL', format4)
            sheet.write(row, 3, '', format4)
            sheet.write(row, 3, team.display_name, format4)
            sheet.write(row, 4, team_data['total_commission'], format5)
            sheet.write(row, 5, team_data['lead_commission'], format5)
            sheet.write(row, 6, team_data['total_commission'] + team_data['lead_commission'], format5)
            row+=1
