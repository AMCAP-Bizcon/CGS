# -*- coding: utf-8 -*-
import tempfile
import csv
import os

from odoo import api, fields, models, _
from odoo.addons.cgs.const import CRITERIA_ACCOUNT

class ResPartner(models.Model):
    _inherit = 'res.partner'

    def _customer_report_csv_file_move_to_sftp(self, connection_name):
        header = ['Company', 'COACode', 'SegmentNbr', 'SegmentNbrName', 'SegmentCode', 'SegmentName',
            'SegmentDesc', 'ActiveFlag', 'RefEntityType', 'ShortChar01']
        now = fields.Datetime.now().strftime("%Y-%m-%d")
        file_fd, file_path = tempfile.mkstemp(suffix='.csv', prefix='partner_accounting_report_'+now)
        with open(file_path, 'w') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=header)
            writer.writeheader()
            domain = [('active', '=', True)] + CRITERIA_ACCOUNT
            config = self.env['ir.config_parameter'].sudo()
            company_ids_to_process = [i for i in map(int, config.get_param(
                'cgs.company_ids_for_receipts_reports').split(','))]
            if company_ids_to_process:
                domain.append(('company_id', 'in', company_ids_to_process))
            for partner in self.env['res.partner'].search(domain):
                writer.writerow({
                    'Company': partner.company_id.name or ' ',
                    'COACode': 'COA',
                    'SegmentNbr': 4,
                    'SegmentNbrName': 'GL Reference 1',
                    'SegmentCode': partner.number,
                    'SegmentName': partner.name,
                    'SegmentDesc': partner.display_name,
                    'ActiveFlag': 1,
                    'RefEntityType': 'MCC',
                    'ShortChar01': partner.number
                })
        csvfile.close()
        connection = self.env['sftp.connection'].search([('name','=', connection_name)], limit=1)
        # if not connection:
        #     error message(history)
        connection.sftp_send(file_path)
        os.remove(file_path)
